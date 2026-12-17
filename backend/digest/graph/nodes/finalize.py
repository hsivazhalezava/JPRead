"""Pick the draft to publish and record the result.

M1 ends after the grader. The fidelity checker, translator, annotation and speech come in M2.
"""

from __future__ import annotations

from digest import db
from digest.grading.rules import GradeReport
from digest.graph.deps import Deps
from digest.graph.state import LessonState
from digest.models import Article, LessonResult
from digest.sources.wikinews import attribution as wikinews_attribution
from digest.text import length_ratio, split_sentences


def _easiest(reports: list[GradeReport]) -> int:
    """Index of the easiest draft: fewest level problems, then right length, then coverage
    and unlisted words.
    Ties go to the earlier draft.

    A draft that reached the LLM stage passed every code check, so it beats one that did not:
    the grammar of the other was never checked."""
    scored = [
        (
            r.stage == "llm",
            not r.too_hard,
            -len(r.offending_words),
            -len(r.offending_grammar),
            -len(r.hard_unlisted_words),
            r.length_ok,
            r.coverage,
            -r.unlisted_share,
            -i,
        )
        for i, r in enumerate(reports)
    ]
    return -max(scored)[-1]


def _attribution(article: Article, adapted: bool) -> str:
    if article.source == "wikinews":
        return wikinews_attribution(article, adapted)
    note = " Adapted." if adapted else ""
    return f"{article.title}, {article.author}, {article.url}, {article.licence.code}.{note}"


def finalize(state: LessonState, deps: Deps) -> dict:
    """Choose the draft, update the catalog and record scores.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the result (a LessonResult as JSON) and status.
    """
    article = Article.model_validate(state["article"])
    drafts = state.get("drafts", [])
    reports = [GradeReport.model_validate(r) for r in state.get("grade_reports", [])]
    source_text = state["source_text"]

    if not drafts:
        # N1 target, or a licence that does not allow adaptation: the text is used unmodified.
        chosen = None
        text = source_text
        harder = length_off = False
        estimated = None
    else:
        passed = [i for i, r in enumerate(reports) if r.passed]
        chosen = passed[-1] if passed else _easiest(reports)
        text = drafts[chosen]["text"]
        # Only level problems earn the "harder than requested" label; length is reported apart.
        harder = reports[chosen].too_hard
        length_off = not reports[chosen].length_ok
        estimated = reports[chosen].estimated_level

    part_index = state["part_index"]
    parts_total = state["parts_total"]
    db.finish_part(
        deps.conn, state["catalog_item_id"], parts_done=part_index + 1, parts_total=parts_total
    )

    result = LessonResult(
        article_id=article.id,
        title=article.title,
        url=article.url,
        published_on=article.published_on,
        part=part_index + 1,
        parts_total=parts_total,
        target_level=state["target_level"],
        estimated_level=estimated,
        harder_than_requested=harder,
        length_off_target=length_off,
        drafts_used=len(drafts),
        chosen_draft=None if chosen is None else chosen + 1,
        text=text,
        sentences=split_sentences(text),
        length_ratio=round(length_ratio(text, source_text), 4),
        attribution=_attribution(article, adapted=bool(drafts)),
        generated_in_dev_mode=state["mode"] == "dev",
    )

    if reports and chosen is not None:
        r = reports[chosen]
        deps.tracer.score(deps.trace, "level_pass", 1.0 if r.passed else 0.0)
        deps.tracer.score(deps.trace, "vocab_coverage", r.coverage)
        deps.tracer.score(deps.trace, "length_ratio", r.length_ratio)
    deps.tracer.score(deps.trace, "drafts_used", float(len(drafts)))

    label = (" [harder than requested]" if harder else "") + (
        " [length off target]" if length_off else ""
    )
    deps.progress(f"finalize: using draft {result.chosen_draft or '-'} of {len(drafts)}{label}")
    return {"result": result.model_dump(mode="json"), "status": "ready"}
