"""Save the lesson, or give up on an article no draft was faithful to."""

from __future__ import annotations

from digest import db_articles, db_lessons
from digest.config import Profile
from digest.grading import jmdict
from digest.grading.rules import GradeReport
from digest.graph.deps import Deps
from digest.graph.nodes.translator import lesson_text
from digest.graph.state import LessonState
from digest.models import (
    Article,
    GlossaryItem,
    Lesson,
    RunStatus,
    Sentence,
    Source,
)
from digest.sources.paste import attribution as paste_attribution
from digest.sources.scp_jp import attribution as scp_attribution
from digest.sources.wikinews import attribution as wikinews_attribution
from digest.text import length_ratio, split_sentences

# How often a part of a longer text may fail before the rest of the text is given up.
MAX_PART_FAILURES = 2


def _attribution(article: Article, adapted: bool) -> str:
    if article.source == Source.WIKINEWS:
        return wikinews_attribution(article, adapted)
    if article.source == Source.SCP_JP:
        return scp_attribution(article, adapted)
    if article.source == Source.PASTE:
        return paste_attribution(article, adapted)
    note = " Adapted." if adapted else ""
    return f"{article.title}, {article.author}, {article.url}, {article.licence.code}.{note}"


def finalize(state: LessonState, deps: Deps) -> dict:
    """Save the lesson, update the catalog and record scores. A remake does not change the catalog.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the result (a Lesson as JSON) and status.
    """
    article = Article.model_validate(state["article"])
    drafts = state.get("drafts", [])
    source_text = state["source_text"]
    text, _ = lesson_text(state)
    chosen = state.get("chosen_draft")
    # None for an N1 target, or a licence that does not allow adaptation.
    report = None if chosen is None else GradeReport.model_validate(state["grade_reports"][chosen])
    # Only level problems earn the "harder than requested" label; length is reported apart.
    harder = report is not None and report.too_hard
    length_off = report is not None and not report.length_ok
    glossary = [GlossaryItem.model_validate(g) for g in state.get("glossary", [])]
    from_dictionary = any(g.meaning_source in ("jmdict", "jmdict_parts") for g in glossary)

    lesson = Lesson(
        id=state["run_id"],
        lesson_date=deps.lesson_date,
        article_id=article.id,
        title=article.title,
        url=article.url,
        published_on=article.published_on,
        part=state["part_index"] + 1,
        parts_total=state["parts_total"],
        target_level=state["target_level"],
        estimated_level=report.estimated_level if report else None,
        harder_than_requested=harder,
        length_off_target=length_off,
        drafts_used=len(drafts),
        chosen_draft=None if chosen is None else chosen + 1,
        text=text,
        source_text=source_text,
        # An unmodified text has not been through annotate.
        sentences=[Sentence.model_validate(s) for s in state.get("sentences", [])]
        or [Sentence(index=i, ja=ja) for i, ja in enumerate(split_sentences(text), 1)],
        glossary=glossary,
        grammar_notes=state.get("grammar_notes", []),
        length_ratio=round(length_ratio(text, source_text), 4),
        # A translation is an adaptation too.
        attribution=_attribution(article, adapted="translation" in state),
        dictionary_credit=jmdict.CREDIT if from_dictionary else None,
        voice_credit=state.get("voice_credit"),
        generated_in_dev_mode=state["mode"] == Profile.LITE,
        trace_id=deps.trace.trace_id if deps.trace else None,
    )
    # The lesson first: a crash in between must not mark the part done without a lesson.
    db_lessons.save_lesson(deps.conn, lesson)
    # Its part is finished already. Even a new updated_at could change which text is continued next.
    if not state.get("remake"):
        db_articles.finish_part(
            deps.conn,
            state["catalog_item_id"],
            parts_done=lesson.part,
            parts_total=lesson.parts_total,
        )

    if report:
        deps.tracer.score(deps.trace, "level_pass", 1.0 if report.passed else 0.0)
        deps.tracer.score(deps.trace, "vocab_coverage", report.coverage)
        deps.tracer.score(deps.trace, "length_ratio", report.length_ratio)
        deps.tracer.score(deps.trace, "fidelity_pass", 1.0)
    deps.tracer.score(deps.trace, "drafts_used", float(len(drafts)))

    label = (" [harder than requested]" if harder else "") + (
        " [length off target]" if length_off else ""
    )
    deps.progress(f"finalize: using draft {lesson.chosen_draft or '-'} of {len(drafts)}{label}")
    # A plain string, see graph/state.py.
    return {"result": lesson.model_dump(mode="json"), "status": RunStatus.READY.value}


def give_up_part(state: LessonState, deps: Deps) -> None:
    """Record that this run made no lesson from its part, and say what new runs will do. A failed
    remake is not recorded, because the part has a lesson.

    Args:
        state: Graph state.
        deps: Node dependencies.
    """
    if state.get("remake"):
        deps.progress("The lesson it was started from stays as it is.")
        return
    part = state.get("part_index", 0)
    given_up = db_articles.fail_part(
        deps.conn,
        state["catalog_item_id"],
        part,
        run_id=state["run_id"],
        max_failures=MAX_PART_FAILURES,
    )
    deps.progress(
        "New runs will skip this article."
        if given_up
        else f"The next lesson from this source tries part {part + 1} of this text again."
    )


def reject(state: LessonState, deps: Deps) -> dict:
    """End the run without a lesson, because every draft failed the guardrail or the fidelity
    check.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the status and error.
    """
    deps.tracer.score(deps.trace, "fidelity_pass", 0.0)
    deps.tracer.score(deps.trace, "drafts_used", float(len(state["drafts"])))
    error = f'No draft of "{state["article"]["title"]}" is faithful to the source.'
    deps.progress(f"reject: {error}")
    give_up_part(state, deps)
    # A plain string, see graph/state.py.
    return {"status": RunStatus.FAILED.value, "error": error, "result": None}
