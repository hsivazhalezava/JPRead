"""Lessons and catalog in the database."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from digest import db, db_articles, db_lessons
from digest.config import Settings
from digest.grading.wordlist import WordList
from tests.conftest import (
    CLEAN_GRAMMAR,
    add_article,
    pick_first_candidate,
)
from tests.graph_helpers import EASY, run


def test_database_does_not_use_wal(settings: Settings) -> None:
    with closing(db.connect(settings.db_path)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")

    with closing(db.connect(settings.db_path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"


def test_lesson_of_an_unknown_article_is_not_saved(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    orphan = outcome.result.model_copy(update={"id": "other", "article_id": "wikinews:404"})
    with pytest.raises(LookupError, match="wikinews:404 is not stored"):
        db_lessons.save_lesson(conn, orphan)
    assert db_lessons.get_lesson(conn, "other") is None


def test_finish_part_never_goes_backwards(conn: sqlite3.Connection) -> None:
    add_article(conn)
    for done, expected in ((2, ("in_progress", 2)), (1, ("in_progress", 2)), (3, ("used", 3))):
        db_articles.finish_part(conn, "wikinews:1", parts_done=done, parts_total=3)
        item = db_articles.get_catalog_item(conn, "wikinews:1")
        assert (item.status, item.parts_done) == expected
    db_articles.finish_part(conn, "wikinews:1", parts_done=1, parts_total=3)
    assert db_articles.get_catalog_item(conn, "wikinews:1").status == "used"


def test_unsplit_item_does_not_hide_one_with_parts_left(conn: sqlite3.Connection) -> None:
    add_article(conn, article_id="wikinews:1")
    add_article(conn, article_id="wikinews:2")
    db_articles.update_catalog_item(
        conn, "wikinews:1", status="in_progress"
    )  # left by older versions
    db_articles.update_catalog_item(conn, "wikinews:2", status="in_progress", parts_total=3)
    conn.execute("UPDATE catalog_items SET updated_at = '2026-01-01' WHERE id = 'wikinews:1'")
    assert db_articles.in_progress_item(conn, "wikinews").id == "wikinews:2"
