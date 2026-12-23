"""Split the article into parts at paragraph boundaries and pick the current part."""

from __future__ import annotations

from digest import db_articles
from digest.graph.deps import Deps
from digest.graph.state import LessonState
from digest.models import ItemStatus
from digest.text import char_count, show_readings, split_parts


def split(state: LessonState, deps: Deps) -> dict:
    """Split the article and pick the current part.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the part count, part index and source text.
    """
    text = state["article"]["text"] or ""
    parts = split_parts(text, deps.settings.part_chars)
    index = min(state.get("part_index", 0), len(parts) - 1)
    db_articles.update_catalog_item(
        deps.conn,
        state["catalog_item_id"],
        status=ItemStatus.IN_PROGRESS,
        parts_total=len(parts),
    )
    deps.progress(
        f"split: {char_count(text)} characters, {len(parts)} part(s); "
        f"using part {index + 1} ({char_count(parts[index])} characters)"
    )
    return {
        "parts_total": len(parts),
        "part_index": index,
        "source_text": show_readings(parts[index]),
        "marked_text": parts[index],
    }
