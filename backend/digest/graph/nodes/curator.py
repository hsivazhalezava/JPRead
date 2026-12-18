"""Curator: choose one of up to N unused candidates (LLM, lite). Skipped for a multi-part
text that is still in progress."""

from __future__ import annotations

from digest import db
from digest.config import Role
from digest.graph.deps import Deps
from digest.graph.state import CuratorChoice, LessonState
from digest.prompts import fence


class NoCandidates(Exception):
    pass


def curator(state: LessonState, deps: Deps) -> dict:
    """Choose the text for this lesson. split marks it in progress, together with its part count.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the catalog item, article and part index.

    Raises:
        NoCandidates: If there are no unused items.
        LookupError: If the chosen item has no article.
        LLMError: If the LLM call fails.
    """
    source = state["source"]
    in_progress = db.in_progress_item(deps.conn, source)
    if in_progress is not None:
        article = db.get_article(deps.conn, in_progress.article_id)
        if article is not None:
            deps.progress(
                f'curator: continuing "{article.title}" part {in_progress.parts_done + 1} '
                f"of {in_progress.parts_total} (no LLM call)"
            )
            return {
                "catalog_item_id": in_progress.id,
                "article": article.model_dump(mode="json"),
                "curator_reason": "Continuing a multi-part text.",
                "part_index": in_progress.parts_done,
            }

    candidates = db.sample_unused(
        deps.conn, source, deps.settings.curator_candidates, seed=state["lesson_date"]
    )
    if not candidates:
        raise NoCandidates(f"No unused {source} items left. Import more or reset the catalog.")

    ids = {c.id for c in candidates}
    listing = "\n\n".join(
        f"id: {c.id}\ntitle: {fence(c.title)}\nopening: {fence(c.opening)}" for c in candidates
    )
    system, user = deps.prompts.curator.render(level=state["target_level"], candidates=listing)

    def validate(choice: CuratorChoice) -> list[str]:
        if choice.candidate_id not in ids:
            return [f"candidate_id {choice.candidate_id!r} is not one of the listed ids"]
        return []

    result = deps.caller.call(
        role=Role.LITE,
        node="curator",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=CuratorChoice,
        repairs_left=deps.repairs_left(state),
        validator=validate,
    )
    choice = result.output
    item = next(c for c in candidates if c.id == choice.candidate_id)
    article = db.get_article(deps.conn, item.article_id)
    if article is None:
        raise LookupError(f"Catalog item {item.id} has no article.")
    tags = [t.strip().lower() for t in choice.content_tags if t.strip()][:5]
    db.set_content_tags(deps.conn, article.id, tags)
    article.content_tags = tags
    deps.progress(f'curator: chose "{article.title}" ({article.published_on}). {choice.reason}')
    return {
        "catalog_item_id": item.id,
        "article": article.model_dump(mode="json"),
        "curator_reason": choice.reason,
        "part_index": 0,
        "repairs_used": state.get("repairs_used", 0) + result.repairs_used,
    }
