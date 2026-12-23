"""Topics the learner leaves out, for every source. No network."""

from __future__ import annotations

import sqlite3

import pytest

from digest import db, db_articles
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.graph.nodes.curator import MAX_ROUNDS
from digest.sources import paste
from tests.conftest import CLEAN_GRAMMAR, SOURCE_TEXT, add_article, pick_first_candidate
from tests.graph_helpers import EASY, run

NONE = {"found": []}


def found(*topics: str) -> dict:
    """A content check answer.

    Args:
        *topics: Topics found.

    Returns:
        A ContentCheck as a dict.
    """
    return {"found": [{"topic": t, "evidence": "x"} for t in topics]}


def test_a_news_text_with_a_left_out_topic_is_replaced_by_another_one(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    ending = "最後の段落だ。"
    for n in range(2):
        add_article(conn, article_id=f"wikinews:{n}", text=SOURCE_TEXT + ending)
    lite = {
        "CuratorChoice": [pick_first_candidate] * 2,
        "ContentCheck": [found("graphic_self_harm"), NONE],
        "GrammarCheck": [CLEAN_GRAMMAR],
    }
    outcome, main, lite_llm, messages = run(settings, conn, words, {"SimplifiedText": [EASY]}, lite)

    assert outcome.status == "ready"
    (left_out,) = {"wikinews:0", "wikinews:1"} - {outcome.result.article_id}
    assert db_articles.get_article(conn, left_out).content_tags == [
        "graphic_self_harm",
        "transport",
    ]
    assert (
        db_articles.get_catalog_item(conn, left_out).status == "unused"
    )  # comes back if it is allowed
    assert [c[0] for c in main.calls].count("SimplifiedText") == 1  # nothing spent on the first
    checks = [user for schema, _, user in lite_llm.calls if schema == "ContentCheck"]
    assert ending in checks[0]  # the whole text, not only the opening
    second_choice = [user for schema, _, user in lite_llm.calls if schema == "CuratorChoice"][1]
    assert f"id: {left_out}\n" not in second_choice
    assert any("graphic self harm" in m for m in messages)


def test_a_left_out_text_is_kept_when_the_next_choice_fails(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    for n in range(2):
        add_article(conn, article_id=f"wikinews:{n}")
    lite = {
        "CuratorChoice": [pick_first_candidate, "not json", "not json"],
        "ContentCheck": [found("sexual_content")],
    }
    failed, _, _, _ = run(settings, conn, words, {}, lite, cp=cp)
    assert failed.status == "failed" and "InvalidOutput" in failed.error
    statuses = [db_articles.get_catalog_item(conn, f"wikinews:{n}").status for n in range(2)]
    assert statuses == ["unused", "unused"]  # the left-out one comes back if it is allowed

    lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    main = {"SimplifiedText": [EASY]}
    resumed, _, _, _ = run(settings, conn, words, main, lite, resume=failed.run_id, cp=cp)
    assert resumed.status == "ready"
    assert (
        "sexual_content"
        not in db_articles.get_article(conn, resumed.result.article_id).content_tags
    )


def test_the_search_stops_after_some_texts(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    for n in range(MAX_ROUNDS + 1):
        add_article(conn, article_id=f"wikinews:{n}")
    lite = {
        "CuratorChoice": [pick_first_candidate] * MAX_ROUNDS,
        "ContentCheck": [found("sexual_content")] * MAX_ROUNDS,
    }
    outcome, main, _, _ = run(settings, conn, words, {}, lite)
    assert outcome.status == "failed" and f"{MAX_ROUNDS} texts in a row" in outcome.error
    assert main.calls == []
    unused = db_articles.sample_unused(conn, "wikinews", 8, "x", without_tags=["sexual_content"])
    assert len(unused) == 1


def test_a_pasted_text_is_kept_until_its_topic_is_allowed(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    article = paste.add(conn, title="日記", text=SOURCE_TEXT)
    stopped, main, _, _ = run(
        settings,
        conn,
        words,
        {},
        {"ContentCheck": [found("graphic_self_harm")]},
        source="paste",
        cp=cp,
    )
    assert stopped.status == "failed" and stopped.resumable
    assert "graphic self harm" in stopped.error and "Settings" in stopped.error
    assert main.calls == []

    # Nothing changed: neither way to try again spends a request.
    again, _, lite, _ = run(
        settings, conn, words, {}, {}, source="paste", resume=stopped.run_id, cp=cp
    )
    assert again.status == "failed" and lite.calls == []
    new, _, lite, _ = run(settings, conn, words, {}, {}, source="paste")
    assert "topics you leave out" in new.error and lite.calls == []

    db.set_setting(conn, "exclude", ["sexual_content"])
    outcome, _, lite, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        source="paste",
        resume=stopped.run_id,
        cp=cp,
    )
    assert outcome.status == "ready" and outcome.result.article_id == article.id
    assert "- graphic_self_harm" not in lite.calls[0][2]


def test_nothing_is_asked_when_nothing_is_left_out(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    db.set_setting(conn, "exclude", [])
    add_article(conn)
    lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, _, lite_llm, _ = run(settings, conn, words, {"SimplifiedText": [EASY]}, lite)
    assert outcome.status == "ready"
    assert "ContentCheck" not in [c[0] for c in lite_llm.calls]


@pytest.mark.parametrize("source", ["wikinews", "paste"])
def test_a_long_text_is_checked_once_for_all_its_parts(
    settings: Settings, conn: sqlite3.Connection, words: WordList, source: str
) -> None:
    text = "\n\n".join([SOURCE_TEXT] * 8)  # 2 parts
    if source == "paste":
        paste.add(conn, title="長い話", text=text)
    else:
        add_article(conn, text=text)
    curator = {"CuratorChoice": [pick_first_candidate]} if source == "wikinews" else {}
    checks = []
    for lite in (curator, {}):
        outcome, _, lite_llm, _ = run(
            settings,
            conn,
            words,
            {"SimplifiedText": [EASY] * 3},
            {**lite, "GrammarCheck": [CLEAN_GRAMMAR] * 3},
            source=source,
        )
        assert outcome.status == "ready"
        checks.append([c[0] for c in lite_llm.calls].count("ContentCheck"))
    assert checks == [1, 0]


def test_a_topic_that_is_not_on_the_list_is_repaired(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    db.set_setting(conn, "exclude", ["sexual_content"])
    paste.add(conn, title="日記", text=SOURCE_TEXT)
    lite = {"ContentCheck": [found("graphic_self_harm"), NONE], "GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, _, lite_llm, _ = run(
        settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="paste"
    )
    assert outcome.status == "ready"
    assert "not one of the listed topics" in lite_llm.calls[1][2]
