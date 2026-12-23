"""Content check: does the chosen text have a topic the learner leaves out (LLM, lite)?

It reads the whole text, because a title and an opening do not show everything. It runs for every
source whose curator has not done that, so a new source needs nothing of its own."""

from __future__ import annotations

from digest import db, db_articles
from digest.graph.deps import Deps
from digest.graph.nodes.curator import MAX_ROUNDS, REASONS, NoCandidates
from digest.graph.state import ContentCheck, LessonState, is_story
from digest.models import Article, Exclusion, Source
from digest.prompts import fence
from digest.text import show_readings


def _needs_check(state: LessonState, deps: Deps) -> bool:
    if is_story(state):
        return False  # the curator read it in full
    item = db_articles.get_catalog_item(deps.conn, state["catalog_item_id"])
    return item is None or item.parts_total is None  # else it was checked before its first part


def _ask(
    state: LessonState, deps: Deps, article: Article, exclude: list[Exclusion]
) -> tuple[list[Exclusion], int]:
    """Returns the topics found, and the repairs used so far in the run."""
    system, user = deps.prompts.content_check.render(
        topics="\n".join(f"- {kind}: {REASONS[kind]}" for kind in exclude),
        title=fence(article.title),
        source_text=fence(show_readings(article.text or "")),
    )

    def validate(out: ContentCheck) -> list[str]:
        return [
            f"{t.topic!r} is not one of the listed topics"
            for t in out.found
            if t.topic not in exclude
        ]

    result = deps.caller.call(
        node="content_check",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=ContentCheck,
        repairs_left=deps.repairs_left(state),
        validator=validate,
    )
    found = sorted({t.topic for t in result.output.found})
    return found, state.get("repairs_used", 0) + result.repairs_used


def content_check(state: LessonState, deps: Deps) -> dict:
    """Check the chosen text, and leave it out if it has an excluded topic.

    The topic is stored as a content tag, like for SCP stories: the text is not offered again
    until the learner allows the topic.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update that says whether the text is left out.

    Raises:
        NoCandidates: If a pasted text is left out, or too many texts in a row were.
        LLMError: If the LLM call fails.
    """
    exclude = db.content_exclusions(deps.conn, deps.settings.content_exclude)
    if not exclude or not _needs_check(state, deps):
        return {"left_out": False}
    article = db_articles.get_article(deps.conn, state["article"]["id"])
    if article is None:
        raise LookupError(f"Article {state['article']['id']} is not stored.")

    # Tagged already when a run that stopped here is tried again.
    found, repairs_used = (
        [kind for kind in exclude if kind in article.content_tags],
        state.get("repairs_used", 0),
    )
    if not found:
        found, repairs_used = _ask(state, deps, article, exclude)
    if not found:
        deps.progress("content_check: none of the topics you leave out")
        return {"left_out": False, "repairs_used": repairs_used}

    db_articles.set_content_tags(deps.conn, article.id, sorted({*article.content_tags, *found}))
    topics = ", ".join(kind.replace("_", " ") for kind in found)
    deps.progress(f'content_check: left out "{article.title}": {topics}')
    if article.source == Source.PASTE:
        raise NoCandidates(
            f'"{article.title}" has a topic you leave out: {topics}. The text is kept. To use '
            "it, allow the topic in Settings and try again."
        )
    count = state.get("left_out_count", 0) + 1
    if count >= MAX_ROUNDS:
        raise NoCandidates(
            f"{count} texts in a row have topics you leave out. They will not be offered again: "
            "start a new lesson to look further."
        )
    return {
        "left_out": True,
        "left_out_count": count,
        "repairs_used": repairs_used,
        # Let go of the text: if the next choice fails, the run must not give up on this one.
        "catalog_item_id": None,
        "article": None,
    }
