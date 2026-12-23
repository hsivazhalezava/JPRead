"""Curator: choose one of up to N unused candidates (LLM, lite). Skipped for a multi-part
text that is still in progress, and for pasted texts, which the learner chose.

Candidates are sampled anew for each run. News is chosen from the title and opening. SCP stories
are sampled from the shortest ones and read in full, because the curator also finds what has to be
left out (docs/areas/sources.md)."""

from __future__ import annotations

from collections.abc import Callable

from digest import db, db_articles
from digest.graph.deps import Deps
from digest.graph.state import CuratorChoice, LessonState, RejectReason, StoryChoice
from digest.models import Article, CatalogItem, Exclusion, ItemStatus, Source
from digest.prompts import fence
from digest.text import show_readings

# Requests one run may spend on finding a story, if every candidate is rejected.
MAX_ROUNDS = 3
UNREADABLE: RejectReason = "unreadable"
REASONS: dict[RejectReason, str] = {
    "sexual_content": "sexual acts, sexual violence or sexualised description",
    "graphic_self_harm": "suicide or self-harm described in detail. A mention is not enough",
    UNREADABLE: "not normal Japanese prose or dialogue, as described above",
}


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
        NoCandidates: If there are no unused items, or every story read was rejected.
        LookupError: If the chosen item has no article.
        LLMError: If the LLM call fails.
    """
    source = state["source"]
    if source == Source.PASTE:
        pasted = db_articles.next_pasted(deps.conn, without_tags=_exclude(deps))
        if pasted is None:
            raise _no_candidates(source, deps)
    else:
        pasted = None
    if pasted is not None and pasted.status == ItemStatus.UNUSED:
        article = _article(deps, pasted)
        deps.progress(f'curator: pasted text "{article.title}" (no LLM call)')
        return {
            "catalog_item_id": pasted.id,
            "article": article.model_dump(mode="json"),
            "curator_reason": "You pasted it.",
            "part_index": 0,
        }
    in_progress = db_articles.in_progress_item(deps.conn, source)
    if in_progress is not None:
        article = db_articles.get_article(deps.conn, in_progress.article_id)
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
    return _choose_story(state, deps) if source == Source.SCP_JP else _choose_news(state, deps)


def _exclude(deps: Deps) -> list[Exclusion]:
    return db.content_exclusions(deps.conn, deps.settings.content_exclude)


def _no_candidates(source: str, deps: Deps) -> NoCandidates:
    unused = db_articles.catalog_counts(deps.conn, source).get(ItemStatus.UNUSED, 0)
    if source == Source.PASTE:
        if unused:
            return NoCandidates(
                "The pasted texts that are waiting have topics you leave out in Settings."
            )
        return NoCandidates("No pasted text is waiting. Paste one on the Library screen.")
    if not db_articles.catalog_counts(deps.conn, source):
        command = "scp" if source == Source.SCP_JP else source
        return NoCandidates(f"No {source} items yet. Run `digest import {command}`.")
    if source == Source.SCP_JP:
        return NoCandidates(
            "No stories left: each one was used or left out. Settings has what to leave out."
        )
    if unused:
        return NoCandidates(f"The {source} items left have topics you leave out in Settings.")
    return NoCandidates(f"No unused {source} items left.")


def _article(deps: Deps, item: CatalogItem) -> Article:
    article = db_articles.get_article(deps.conn, item.article_id)
    if article is None:
        raise LookupError(f"Catalog item {item.id} has no article.")
    return article


def _chosen(
    deps: Deps, item: CatalogItem, choice: CuratorChoice | StoryChoice, repairs_used: int
) -> dict:
    article = _article(deps, item)
    tags = [t.strip().lower() for t in choice.content_tags if t.strip()][:5]
    db_articles.set_content_tags(deps.conn, article.id, tags)
    article.content_tags = tags
    deps.progress(f'curator: chose "{article.title}" ({article.published_on}). {choice.reason}')
    return {
        "catalog_item_id": item.id,
        "article": article.model_dump(mode="json"),
        "curator_reason": choice.reason,
        "part_index": 0,
        "repairs_used": repairs_used,
    }


def _ask[C: (CuratorChoice, StoryChoice)](
    state: LessonState,
    deps: Deps,
    prompt: tuple[str, str],
    schema: type[C],
    validator: Callable[[C], list[str]],
    repairs_used: int,
) -> tuple[C, int]:
    """Send the candidates to the model.

    Returns:
        The choice, and the repairs used so far in the run.
    """
    system, user = prompt
    result = deps.caller.call(
        node="curator",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=schema,
        repairs_left=deps.repairs_left({"repairs_used": repairs_used}),
        validator=validator,
    )
    return result.output, repairs_used + result.repairs_used


def _choose_news(state: LessonState, deps: Deps) -> dict:
    source = state["source"]
    candidates = db_articles.sample_unused(
        deps.conn,
        source,
        deps.settings.curator_candidates,
        seed=state["run_id"],
        without_tags=_exclude(deps),
    )
    if not candidates:
        raise _no_candidates(source, deps)

    ids = {c.id for c in candidates}
    listing = "\n\n".join(
        f"id: {c.id}\ntitle: {fence(c.title)}\nopening: {fence(c.opening)}" for c in candidates
    )
    prompt = deps.prompts.curator.render(level=state["target_level"], candidates=listing)

    def validate(choice: CuratorChoice) -> list[str]:
        if choice.candidate_id not in ids:
            return [f"candidate_id {choice.candidate_id!r} is not one of the listed ids"]
        return []

    choice, repairs_used = _ask(
        state, deps, prompt, CuratorChoice, validate, state.get("repairs_used", 0)
    )
    item = next(c for c in candidates if c.id == choice.candidate_id)
    return _chosen(deps, item, choice, repairs_used)


def _story_errors(choice: StoryChoice, ids: set[str], reasons: list[RejectReason]) -> list[str]:
    """What is wrong with the curator's answer."""
    rejected = {r.candidate_id for r in choice.rejected}
    errors = [f"rejected id {i!r} is not one of the listed ids" for i in sorted(rejected - ids)]
    errors += [
        f"{r.reason!r} is not one of the listed reasons"
        for r in choice.rejected
        if r.reason not in reasons
    ]
    if choice.candidate_id in rejected:
        errors.append(f"candidate_id {choice.candidate_id!r} is also in rejected")
    elif not choice.candidate_id and rejected != ids:
        errors.append("candidate_id is empty, but not every candidate is rejected")
    elif choice.candidate_id and choice.candidate_id not in ids:
        errors.append(f"candidate_id {choice.candidate_id!r} is not one of the listed ids")
    return errors


def _choose_story(state: LessonState, deps: Deps) -> dict:
    """Choose among some of the shortest stories. A rejected one gets the reasons as content tags,
    so it is not read again, and comes back if the learner stops leaving that content out."""
    source = state["source"]
    reasons = [*_exclude(deps), UNREADABLE]
    repairs_used = state.get("repairs_used", 0)

    for _ in range(MAX_ROUNDS):
        candidates = db_articles.sample_shortest_unused(
            deps.conn,
            source,
            deps.settings.curator_candidates,
            seed=state["run_id"],
            without_tags=reasons,
            pool=deps.settings.curator_story_pool,
        )
        if not candidates:
            raise _no_candidates(source, deps)
        ids = {c.id for c in candidates}
        articles = {c.id: _article(deps, c) for c in candidates}
        listing = "\n\n".join(
            f"id: {c.id}\ntitle: {fence(c.title)}\ntext:\n"
            + fence(show_readings(articles[c.id].text or ""))
            for c in candidates
        )
        prompt = deps.prompts.curator_scp.render(
            level=state["target_level"],
            reasons="\n".join(f"- {r}: {REASONS[r]}" for r in reasons),
            candidates=listing,
        )
        choice, repairs_used = _ask(
            state,
            deps,
            prompt,
            StoryChoice,
            lambda choice, ids=ids: _story_errors(choice, ids, reasons),
            repairs_used,
        )
        for c in candidates:
            found = sorted({r.reason for r in choice.rejected if r.candidate_id == c.id})
            if found:
                # Added to the tags it has: an excluded kind that is allowed now may be one of them.
                tags = sorted({*articles[c.id].content_tags, *found})
                db_articles.set_content_tags(deps.conn, c.article_id, tags)
                deps.progress(f'curator: left out "{c.title}": {", ".join(found)}')
        if choice.candidate_id:
            item = next(c for c in candidates if c.id == choice.candidate_id)
            return _chosen(deps, item, choice, repairs_used)
    raise NoCandidates(
        f"None of the {MAX_ROUNDS * deps.settings.curator_candidates} stories read can be "
        "used. They will not be read again: start a new lesson to look further."
    )
