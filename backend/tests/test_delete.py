"""Deleting a lesson, or its whole text, with everything made from it."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

from digest import db, db_articles, db_lessons
from digest.config import Settings
from digest.delete import delete_lesson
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

    def make(
        source: str = "wikinews", *, stopped: bool = False, remake: str | None = None
    ) -> tuple[str, Lesson | None]:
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
                remake=remake,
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

    delete_lesson(settings, conn, first_id, offer_again=False)

    assert not own.exists() and not own.with_suffix(".json").exists()
    assert shared.exists() and shared.with_suffix(".json").exists()
    assert checkpoint_values(settings, first_id) is None
    assert checkpoint_values(settings, second_id) is not None

    delete_lesson(settings, conn, second_id, offer_again=False)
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

    delete_lesson(settings, conn, first_id, offer_again=offer_again)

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

    delete_lesson(settings, conn, lesson_id, offer_again=False)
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

    delete_lesson(settings, conn, lesson_id, offer_again=True)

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

    delete_lesson(settings, conn, lesson_id, offer_again=offer_again)

    assert checkpoint_values(settings, stopped_id) is None
    if offer_again:
        assert db_articles.next_pasted(conn, []).id == article.id
        assert rows_with(conn, "私の日記") == {"articles", "catalog_items"}
    else:
        assert rows_with(conn, "私の日記") == rows_with(conn, article.id) == set()


# --- versions of one part -----------------------------------------------------------------------


def catalog_status(conn: sqlite3.Connection) -> str:
    """Status of the only text."""
    return db_articles.get_catalog_item(conn, "wikinews:1").status


@pytest.mark.parametrize("delete_old", [True, False])
def test_deleting_one_version_leaves_the_other_and_the_text(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun, delete_old: bool
) -> None:
    add_article(conn)
    old_id, old = make_run()
    new_id, new = make_run(remake=old_id)
    gone, kept, kept_lesson = (old_id, new_id, new) if delete_old else (new_id, old_id, old)
    for lesson_id in (old_id, new_id):
        db_lessons.save_progress(conn, lesson_id, step="read", finished=False)

    # Has no effect while the text has a lesson.
    delete_lesson(settings, conn, gone, offer_again=True)

    assert db_lessons.lesson_ids(conn) == [kept]
    assert db_lessons.get_lesson(conn, kept) == kept_lesson
    assert set(db_lessons.lessons_progress(conn)) == {kept}
    assert db_lessons.newer_lesson(conn, kept) is None
    assert db.get_run(conn, gone) is None and db.get_run(conn, kept) is not None
    assert checkpoint_values(settings, gone) is None
    assert checkpoint_values(settings, kept) is not None
    # Both have the same sentences here, so also the same audio.
    assert all((settings.data_dir / s.audio_path).exists() for s in kept_lesson.sentences)
    assert catalog_status(conn) == "used"
    remakes = [tuple(row) for row in conn.execute("SELECT * FROM remakes")]
    assert remakes == ([(new_id, None)] if delete_old else [])
    # The one that is left can be remade.
    assert make_run(remake=kept)[1].source_text == old.source_text


def test_of_three_versions_the_first_stays_outdated_without_the_middle_one(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun
) -> None:
    add_article(conn)
    first, _ = make_run()
    second, _ = make_run(remake=first)
    third, _ = make_run(remake=second)

    delete_lesson(settings, conn, second, offer_again=False)
    assert db_lessons.newer_lesson(conn, first) == third

    delete_lesson(settings, conn, third, offer_again=False)
    assert db_lessons.newer_lesson(conn, first) is None


@pytest.mark.parametrize(("offer_again", "status"), [(False, "used"), (True, "unused")])
def test_the_last_version_decides_what_happens_to_the_text(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun, offer_again: bool, status: str
) -> None:
    add_article(conn)
    old_id, _ = make_run()
    new_id, _ = make_run(remake=old_id)
    delete_lesson(settings, conn, old_id, offer_again=offer_again)
    assert catalog_status(conn) == "used"

    delete_lesson(settings, conn, new_id, offer_again=offer_again)

    assert catalog_status(conn) == status
    assert rows_with(conn, new_id) == rows_with(conn, old_id) == {"llm_calls"}


@pytest.mark.parametrize("has_checkpoint", [True, False])
@pytest.mark.parametrize("other_version", [True, False])
def test_a_lesson_takes_its_unfinished_remakes_with_it(
    settings: Settings,
    conn: sqlite3.Connection,
    make_run: MakeRun,
    other_version: bool,
    has_checkpoint: bool,
) -> None:
    add_article(conn)
    old_id, _ = make_run()
    stopped, _ = make_run(remake=old_id, stopped=True)
    new_id = make_run(remake=old_id)[0] if other_version else None
    if not has_checkpoint:  # the process ended right after the run was stored
        with closing(connect_checkpoints(settings.checkpoint_path)) as cp:
            SqliteSaver(cp).delete_thread(stopped)

    if new_id:  # the stopped one was not started from it
        later, _ = make_run(remake=new_id, stopped=True)
        delete_lesson(settings, conn, new_id, offer_again=False)
        assert db.get_run(conn, later) is None and db.get_run(conn, stopped) is not None
    delete_lesson(settings, conn, old_id, offer_again=False)

    assert db.get_run(conn, stopped) is None
    assert checkpoint_values(settings, stopped) is None
    assert conn.execute("SELECT COUNT(*) FROM remakes").fetchone()[0] == 0


def test_the_only_version_of_a_part_still_takes_the_whole_text(
    settings: Settings, conn: sqlite3.Connection, make_run: MakeRun
) -> None:
    add_article(conn, text=THREE_PARTS)
    first, _ = make_run()
    again, _ = make_run(remake=first)
    second, lesson = make_run()
    assert lesson.part == 2

    delete_lesson(settings, conn, first, offer_again=False)
    assert set(db_lessons.lesson_ids(conn)) == {again, second}
    assert catalog_status(conn) == "in_progress"

    delete_lesson(settings, conn, second, offer_again=False)
    assert db_lessons.lesson_ids(conn) == []
    assert catalog_status(conn) == "used"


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
        delete_lesson(settings, conn, lesson_id, offer_again=False)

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
    delete_lesson(settings, conn, lesson_id, offer_again=False)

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
            delete_lesson(client.settings, conn, lesson_id, offer_again=True)

    assert r.status_code == 409 and "being made" in r.json()["detail"]
    assert client.get(f"/api/lessons/{lesson_id}").status_code == 200
    assert client.delete(f"/api/lessons/{lesson_id}").status_code == 204


def test_the_library_tells_which_lessons_are_of_one_text(client: ApiClient) -> None:
    start_and_wait(client)
    [summary] = client.get("/api/lessons").json()
    assert summary["article_id"] == "wikinews:1"
