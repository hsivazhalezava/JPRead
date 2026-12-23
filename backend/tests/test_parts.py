"""Texts with several parts, from the first to the last, and pasted texts. No network."""

from __future__ import annotations

import sqlite3
from dataclasses import replace

import pytest

from digest import db_articles
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.runner import RunOutcome
from digest.sources import paste
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    add_article,
    pick_first_candidate,
    text_of_ratio,
)
from tests.graph_helpers import EASY, run
from tests.test_scp_lessons import choice

NOT_FAITHFUL = {
    "issues": [
        {
            "kind": "claim",
            "source_quote": "公開した",
            "draft_quote": "作りました",
            "explanation": "It was shown.",
            "severity": "major",
        }
    ]
}


def numbered(parts: int) -> str:
    """A text whose parts can be told apart.

    Args:
        parts: Number of parts it is split into.

    Returns:
        The text.
    """
    return "\n\n".join(f"町の駅{'あいう'[n]}。" + SOURCE_TEXT * 4 for n in range(parts))


EASY_PART = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT * 4, 0.78)}


def make_part(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    source: str,
    *,
    faithful: bool = True,
    **lite: list[object],
) -> tuple[RunOutcome, FakeClient, FakeClient, list[str]]:
    """Run the next lesson of a source.

    Args:
        settings: Test settings.
        conn: Database connection.
        words: Word list.
        source: Source.
        faithful: Whether the drafts pass the fidelity check.
        **lite: Curator answers by schema name.

    Returns:
        As graph_helpers.run.
    """
    main: dict[str, list[object]] = {"SimplifiedText": [dict(EASY_PART) for _ in range(3)]}
    if not faithful:
        main["FidelityCheck"] = [NOT_FAITHFUL] * 3
    return run(
        settings,
        conn,
        words,
        main,
        {"GrammarCheck": [CLEAN_GRAMMAR] * 3, **lite},
        source=source,
    )


@pytest.mark.parametrize("source", ["wikinews", "scp_jp", "paste"])
def test_the_next_lessons_continue_a_text_to_its_last_part(
    settings: Settings, conn: sqlite3.Connection, words: WordList, source: str
) -> None:
    if source == "paste":
        article = paste.add(conn, title="長い話", text=numbered(3))
    else:
        article = add_article(conn, article_id=f"{source}:long", source=source, text=numbered(3))
    curator = {
        "wikinews": {"CuratorChoice": [pick_first_candidate]},
        "scp_jp": {"StoryChoice": [choice(article.id)]},
        "paste": {},
    }[source]

    for n in range(3):
        # The curator is asked for the first part only: there is no answer for a second request.
        outcome, main, _, _ = make_part(
            settings, conn, words, source, **(curator if n == 0 else {})
        )
        lesson = outcome.result
        assert (lesson.part, lesson.parts_total) == (n + 1, 3)
        assert lesson.source_text.startswith(f"町の駅{'あいう'[n]}。")
        assert lesson.source_text in main.calls[0][2]  # each step sees its own part
        done = db_articles.get_catalog_item(conn, article.id)
        assert (done.parts_done, done.status) == (n + 1, "used" if n == 2 else "in_progress")


def test_a_failed_part_is_tried_once_more_and_then_the_text_is_given_up(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    # More requests than a day allows.
    limits = {model: replace(limit, rpd=100) for model, limit in settings.limits.items()}
    settings = replace(settings, limits=limits)
    article = add_article(conn, text=numbered(3))
    curator = {"CuratorChoice": [pick_first_candidate]}
    make_part(settings, conn, words, "wikinews", **curator)

    failed, _, _, messages = make_part(settings, conn, words, "wikinews", faithful=False)
    assert failed.status == "failed" and any("part 2 of this text again" in m for m in messages)
    second, *_ = make_part(settings, conn, words, "wikinews")
    assert second.result.part == 2

    # A failure of one part does not count against the next one.
    make_part(settings, conn, words, "wikinews", faithful=False)
    assert db_articles.get_catalog_item(conn, article.id).status == "in_progress"
    _, _, _, messages = make_part(settings, conn, words, "wikinews", faithful=False)
    assert db_articles.get_catalog_item(conn, article.id).status == "failed"
    assert "New runs will skip this article." in messages


def test_a_part_with_unusable_answers_is_tried_once_more(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    article = add_article(conn, text=numbered(2))
    for curator, status in (
        ({"CuratorChoice": [pick_first_candidate]}, "in_progress"),
        ({}, "failed"),
    ):
        outcome, *_ = run(settings, conn, words, {"SimplifiedText": ["", ""]}, curator)
        assert outcome.status == "failed"
        assert db_articles.get_catalog_item(conn, article.id).status == status


def test_a_text_pasted_last_comes_before_the_one_in_progress(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    long = paste.add(conn, title="長い話", text=numbered(2))
    make_part(settings, conn, words, "paste")
    diary = paste.add(conn, title="日記", text=SOURCE_TEXT)

    lite = {"GrammarCheck": [CLEAN_GRAMMAR]}
    newest, *_ = run(settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="paste")
    assert newest.result.article_id == diary.id
    continued, *_ = make_part(settings, conn, words, "paste")
    assert (continued.result.article_id, continued.result.part) == (long.id, 2)


def test_a_pasted_text_has_its_own_prompt_that_keeps_relative_dates(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    paste.add(conn, title="日記", text=SOURCE_TEXT + "昨年も今日も駅に行った。")
    lite = {"GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, main, _, _ = run(
        settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="paste"
    )
    assert outcome.status == "ready" and outcome.result.drafts_used == 1
    system = main.calls[0][1]
    assert "diary" in system and "Never write 今日" not in system
