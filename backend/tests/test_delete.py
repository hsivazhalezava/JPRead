"""Deleting a text with everything made from it."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest

from digest import db, db_articles, db_lessons
from digest.config import Settings
from digest.delete import delete_text
from digest.grading.wordlist import WordList
from digest.graph.nodes.speech import regenerate_audio
from digest.llm.errors import RateLimited
from digest.models import Lesson
from digest.runner import RunLocked, checkpoint_values, connect_checkpoints, run_lock
from digest.sources import paste
from digest.sync import sync_lessons
from tests.api_helpers import ApiClient, comments, send_to_coach, start_and_wait
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    SOURCE_TEXT,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    text_of_ratio,
)
from tests.graph_helpers import EASY, run

THREE_PARTS = "\n".join(text_of_ratio(EASY_SENTENCE, "あ" * 1150, 1.0) for _ in range(3))
QUOTA_USED_UP = RateLimited("day", None, "429")

MakeRun = Callable[..., tuple[str, Lesson | None]]


@pytest.fixture
def make_run(settings: Settings, conn: sqlite3.Connection, words: WordList) -> MakeRun:
    """Run the next lesson of a source, with audio and with the checkpoints in their real file."""

    def make(source: str = "wikinews", *, stopped: bool = False) -> tuple[str, Lesson | None]:
        with closing(connect_checkpoints(settings.checkpoint_path)) as cp:
            outcome, *_ = run(
                settings,
                conn,
                words,
                {"SimplifiedText": [QUOTA_USED_UP] if stopped else [EASY] * 3},
                {
                    "CuratorChoice": [pick_first_candidate],
                    "GrammarCheck": [CLEAN_GRAMMAR] * 3,
                },
                source=source,
                cp=cp,
                speech=FakeSpeech(settings.audio_dir),
            )
        assert (outcome.result is None) == stopped, outcome.error
        return outcome.run_id, outcome.result

    return make


def rows_with(conn: sqlite3.Connection, value: str) -> set[str]:
    """Tables that have a value in any column."""
    tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    return {
        table
        for table in tables
        for row in conn.execute(f"SELECT * FROM {table}")
        if any(value in str(cell) for cell in tuple(row))
    }


def test_nothing_of_the_lesson_or_its_run_is_left_but_the_requests(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    lesson_id = start_and_wait(client)
    client.put(f"/api/lessons/{lesson_id}/progress", json={"step": "read"})
    client.post(f"/api/lessons/{lesson_id}/rating", json={"rating": "right"})
    client.fakes.coach.script = {"CoachAnswer": [comments((1, True))]}
    assert send_to_coach(client, lesson_id, s1="A train.").status_code == 200
    db_articles.fail_part(conn, "wikinews:1", 0, run_id=lesson_id, max_failures=2)
    assert rows_with(conn, lesson_id) == {
        "lessons",
        "lesson_progress",
        "lesson_ratings",
        "coach_feedback",
        "part_failures",
        "runs",
        "run_models",
        "llm_calls",
    }
    spent = "SELECT * FROM llm_calls LEFT JOIN llm_costs ON call_id = id ORDER BY id"
    before = [tuple(r) for r in conn.execute(spent)]

    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 204

    assert rows_with(conn, lesson_id) == {"llm_calls"}
    assert before and [tuple(r) for r in conn.execute(spent)] == before
    assert client.get(f"/api/lessons/{lesson_id}").status_code == 404
    assert client.get(f"/api/runs/{lesson_id}/making").status_code == 404
    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 404


def test_checkpoints_and_files_are_deleted_but_not_those_of_another_lesson(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun
) -> None:
    add_article(conn, article_id="wikinews:1")
    first_id, first = make_run()
    add_article(conn, article_id="wikinews:2")
    second_id, second = make_run()
    shared = settings.data_dir / first.sentences[0].audio_path
    assert first.sentences[0].audio_path == second.sentences[0].audio_path
    own = settings.audio_dir / "own.wav"
    for path in (own, own.with_suffix(".json"), shared.with_suffix(".json")):
        path.write_bytes(b"x")
    sentences = [s.model_copy() for s in first.sentences]
    sentences[-1].audio_path = own.relative_to(settings.data_dir).as_posix()
    db_lessons.update_lesson(conn, first.model_copy(update={"sentences": sentences}))

    delete_text(settings, conn, first_id, offer_again=False)

    assert not own.exists() and not own.with_suffix(".json").exists()
    assert shared.exists() and shared.with_suffix(".json").exists()
    assert checkpoint_values(settings, first_id) is None
    assert checkpoint_values(settings, second_id) is not None

    delete_text(settings, conn, second_id, offer_again=False)
    assert list(settings.audio_dir.iterdir()) == []


def test_the_files_of_a_book_are_deleted(
    client: ApiClient, conn: sqlite3.Connection, book_files: dict[str, bytes]
) -> None:
    lesson_id = start_and_wait(client, source="tadoku")
    folder = client.settings.downloads_dir / "tadoku"
    assert {p.name for p in folder.iterdir()} == set(book_files)

    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 204

    assert list(folder.iterdir()) == []
    assert db_articles.unread_tadoku_books(conn, 0) == []


def test_a_book_can_be_offered_again(
    client: ApiClient, conn: sqlite3.Connection, book_files: dict[str, bytes]
) -> None:
    lesson_id = start_and_wait(client, source="tadoku")

    assert client.delete(f"/api/lessons/{lesson_id}?offer_again=true").status_code == 204

    assert [book.id for book in db_articles.unread_tadoku_books(conn, 0)] == [1]


@pytest.mark.parametrize("offer_again", [False, True])
def test_one_part_deletes_the_lessons_and_stopped_runs_of_the_whole_text(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun, offer_again: bool
) -> None:
    add_article(conn, article_id="wikinews:other")
    other_id, _ = make_run()
    db_articles.offer_again(conn, "wikinews:other")
    other_stopped, _ = make_run(stopped=True)
    db_articles.never_offer_again(conn, "wikinews:other")
    add_article(conn, article_id="wikinews:long", text=THREE_PARTS)
    first_id, first = make_run()
    second_id, second = make_run()
    stopped_id, _ = make_run(stopped=True)
    assert [(x.part, x.parts_total) for x in (first, second)] == [(1, 3), (2, 3)]

    delete_text(settings, conn, first_id, offer_again=offer_again)

    assert db_lessons.lesson_ids(conn) == [other_id]
    for run_id in (first_id, second_id, stopped_id):
        assert db.get_run(conn, run_id) is None
        assert checkpoint_values(settings, run_id) is None
    for run_id in (other_id, other_stopped):
        assert db.get_run(conn, run_id) is not None
        assert checkpoint_values(settings, run_id) is not None


def test_without_the_option_a_text_and_its_remaining_parts_are_not_offered_again(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun
) -> None:
    article = add_article(conn, text=THREE_PARTS)
    lesson_id, _ = make_run()
    assert db_articles.in_progress_item(conn, "wikinews") is not None

    delete_text(settings, conn, lesson_id, offer_again=False)
    add_article(conn, text=THREE_PARTS)  # imported again

    assert db_articles.get_catalog_item(conn, article.id).status == "used"
    assert db_articles.in_progress_item(conn, "wikinews") is None
    assert db_articles.sample_unused(conn, "wikinews", 5, "seed", []) == []


def test_with_the_option_a_text_starts_again_and_its_topics_are_checked_again(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun
) -> None:
    article = add_article(conn, text=THREE_PARTS)
    make_run()
    lesson_id, lesson = make_run()
    assert lesson.part == 2
    db_articles.fail_part(conn, article.id, 2, run_id="x", max_failures=1)
    db.set_setting(conn, "exclude", ["graphic_self_harm"])

    delete_text(settings, conn, lesson_id, offer_again=True)

    assert conn.execute("SELECT COUNT(*) FROM part_failures").fetchone()[0] == 0
    new_id, new = make_run()
    assert (new.article_id, new.part, new.parts_total) == (article.id, 1, 3)
    assert "content_check" in [c["node"] for c in db.llm_calls_for_run(conn, new_id)]


@pytest.mark.parametrize("offer_again", [False, True])
def test_a_pasted_text_is_erased_unless_it_is_offered_again(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun, offer_again: bool
) -> None:
    article = paste.add(conn, title="私の日記", text=SOURCE_TEXT)
    stopped_id, _ = make_run("paste", stopped=True)
    lesson_id, _ = make_run("paste")

    delete_text(settings, conn, lesson_id, offer_again=offer_again)

    assert checkpoint_values(settings, stopped_id) is None
    if offer_again:
        assert db_articles.next_pasted(conn, []).id == article.id
        assert rows_with(conn, "私の日記") == {"articles", "catalog_items"}
    else:
        assert rows_with(conn, "私の日記") == rows_with(conn, article.id) == set()


def test_a_failure_halfway_deletes_nothing(
    settings: Settings,
    conn: sqlite3.Connection,
    make_run: MakeRun,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add_article(conn)
    lesson_id, lesson = make_run()

    def fail(*args: object) -> None:
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(db_articles, "never_offer_again", fail)
    with pytest.raises(sqlite3.OperationalError):
        delete_text(settings, conn, lesson_id, offer_again=False)

    assert db_lessons.get_lesson(conn, lesson_id) == lesson
    assert checkpoint_values(settings, lesson_id) is not None
    assert all((settings.data_dir / s.audio_path).exists() for s in lesson.sentences)


def test_audio_or_sync_that_ends_after_the_delete_does_not_bring_the_lesson_back(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    make_run: MakeRun,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add_article(conn)
    lesson_id, lesson = make_run()
    stale = [s.model_copy(update={"tokens": []}) for s in lesson.sentences]
    stale_lesson = lesson.model_copy(update={"sentences": stale})
    delete_text(settings, conn, lesson_id, offer_again=False)

    messages: list[str] = []
    engine = FakeSpeech(settings.audio_dir)
    assert regenerate_audio(conn, lesson, engine, settings.data_dir, messages.append) is None
    assert "deleted meanwhile" in messages[-1]
    monkeypatch.setattr(db_lessons, "lesson_ids", lambda conn: [lesson_id])
    monkeypatch.setattr(db_lessons, "get_lesson", lambda conn, _: stale_lesson)
    assert list(sync_lessons(conn, words)) == []

    assert conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0] == 0


def test_deleting_is_refused_while_a_lesson_is_being_made(
    client: ApiClient, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = start_and_wait(client)
    lock: Path = client.settings.data_dir / "run.lock"

    with run_lock(lock):
        r = client.delete(f"/api/lessons/{lesson_id}")
        with pytest.raises(RunLocked):
            delete_text(client.settings, conn, lesson_id, offer_again=True)

    assert r.status_code == 409 and "being made" in r.json()["detail"]
    assert client.get(f"/api/lessons/{lesson_id}").status_code == 200
    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 204


def test_the_library_tells_which_lessons_are_of_one_text(client: ApiClient) -> None:
    start_and_wait(client)
    [summary] = client.get("/api/lessons").json()
    assert summary["article_id"] == "wikinews:1"
