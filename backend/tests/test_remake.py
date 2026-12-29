"""Remakes: a new run from the source text of a saved lesson. No network."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import date

import pytest

from digest import db, db_lessons
from digest.config import ModelLimits, Profile, Settings, StepModel
from digest.grading.wordlist import WordList
from digest.models import Book, Lesson
from digest.runner import RemakeError, RunOutcome
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    FAITHFUL,
    SOURCE_TEXT,
    FakeClient,
    add_article,
    pick_first_candidate,
    text_of_ratio,
    translate_all,
)
from tests.graph_helpers import run, unfaithful
from tests.test_parts import numbered

LATER = date(2026, 12, 29)
Make = Callable[..., tuple[RunOutcome, FakeClient, FakeClient, list[str]]]


def drafts(source: str, ratio: float = 0.78) -> list[object]:
    """Three equal drafts, as many as a run can ask for."""
    return [{"text": text_of_ratio(EASY_SENTENCE, source, ratio)} for _ in range(3)]


@pytest.fixture
def make(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> Make:
    """Runs a lesson or a remake with shared checkpoints. A remake has no answer for the curator,
    so a request to it would fail the test."""
    # More requests than a day allows.
    limits = {model: replace(limit, rpd=100) for model, limit in settings.limits.items()}

    def make_(
        *, source_text: str = SOURCE_TEXT, main: dict | None = None, **options: object
    ) -> tuple[RunOutcome, FakeClient, FakeClient, list[str]]:
        lite: dict[str, list[object]] = {"GrammarCheck": [CLEAN_GRAMMAR] * 3}
        if "remake" not in options:
            lite["CuratorChoice"] = [pick_first_candidate]
        script = {"SimplifiedText": drafts(source_text)} | (main or {})
        return run(replace(settings, limits=limits), conn, words, script, lite, cp=cp, **options)

    return make_


def catalog(conn: sqlite3.Connection) -> list[tuple]:
    """Everything the catalog says about the texts, with the failures of their parts."""
    tables = ("catalog_items", "part_failures")
    return [tuple(row) for table in tables for row in conn.execute(f"SELECT * FROM {table}")]


def schemas(client: FakeClient) -> list[str]:
    """What a client was asked for, in order."""
    return [call[0] for call in client.calls]


@pytest.mark.parametrize(("level", "simplified"), [("N2", True), ("N1", False)])
def test_a_remake_starts_from_the_source_text_without_choosing_one(
    conn: sqlite3.Connection, make: Make, level: str, simplified: bool
) -> None:
    add_article(conn)
    old = make()[0].result
    before = catalog(conn)

    outcome, main, lite, _ = make(remake=old.id, level=level, day=LATER)

    new = outcome.result
    assert (new.article_id, new.part, new.source_text) == (old.article_id, 1, old.source_text)
    assert (new.title, new.target_level) == (old.title, level)
    assert not {"CuratorChoice", "ContentCheck"} & set(schemas(lite))
    assert ("SimplifiedText" in schemas(main)) is simplified
    assert old.source_text in main.calls[0][2] or level == "N1"
    assert (new.text == old.source_text) is (level == "N1")
    assert catalog(conn) == before


def test_a_remake_is_a_lesson_of_its_day_and_the_old_one_is_outdated(
    conn: sqlite3.Connection, make: Make
) -> None:
    add_article(conn)
    old = make()[0].result
    assert db_lessons.newer_lesson(conn, old.id) is None

    new = make(remake=old.id, day=LATER)[0].result

    assert new.lesson_date == LATER
    assert db_lessons.latest_lesson_for_date(conn, LATER.isoformat()) == new
    assert db_lessons.newer_lesson(conn, old.id) == new.id
    assert db_lessons.newer_lesson(conn, new.id) is None
    assert db_lessons.get_lesson(conn, old.id) == old
    rows = conn.execute("SELECT run_id, lesson_id FROM remakes").fetchall()
    assert [tuple(row) for row in rows] == [(new.id, old.id)]


@pytest.mark.parametrize(
    "answers",
    [{"FidelityCheck": unfaithful(3)}, {"SimplifiedText": ["", "", ""]}],
    ids=["no faithful draft", "unusable answers"],
)
def test_a_failed_remake_changes_neither_the_lesson_nor_the_catalog(
    conn: sqlite3.Connection, make: Make, answers: dict[str, list[object]]
) -> None:
    add_article(conn)
    old = make()[0].result
    before = catalog(conn)

    outcome, _, _, messages = make(remake=old.id, main=answers)

    assert outcome.status == "failed" and outcome.result is None
    assert "The lesson it was started from stays as it is." in messages
    assert catalog(conn) == before
    assert db_lessons.lesson_ids(conn) == [old.id]
    assert db_lessons.newer_lesson(conn, old.id) is None


def test_remaking_a_part_does_not_change_which_text_or_part_comes_next(
    conn: sqlite3.Connection, make: Make
) -> None:
    text = numbered(3)
    article = add_article(conn, text=text)
    part = SOURCE_TEXT * 4
    first = make(source_text=part)[0].result
    # Another text in progress, changed after this one.
    add_article(conn, article_id="wikinews:2", text=text)
    conn.execute(
        "UPDATE catalog_items SET status = 'in_progress', parts_total = 3, parts_done = 1, "
        "updated_at = '2026-12-18' WHERE id = 'wikinews:2'"
    )
    conn.execute("UPDATE catalog_items SET updated_at = '2026-12-17' WHERE id = ?", (article.id,))

    again = make(source_text=part, remake=first.id)[0].result

    assert (again.part, again.parts_total, again.source_text) == (1, 3, first.source_text)
    following = make(source_text=part)[0].result
    assert (following.article_id, following.part) == (article.id, 2)
    assert db_lessons.newer_lesson(conn, first.id) == again.id  # not the lesson of part 2
    assert db_lessons.newer_lesson(conn, again.id) is None


@pytest.mark.parametrize(("requests", "used"), [(5, "main"), (4, "lite")])
def test_a_remake_uses_the_models_of_a_normal_run_also_the_fallback(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
    make: Make,
    requests: int,
    used: str,
) -> None:
    add_article(conn)
    old = make()[0].result
    conn.execute("DELETE FROM llm_costs")
    conn.execute("DELETE FROM llm_calls")  # the first lesson must not use up the requests
    settings = make_settings(LLM_PROFILE="lite")
    models = settings.models
    steps = settings.profiles[Profile.LITE] | {
        "grammar_check": StepModel(models["main"], None, models["lite"])
    }
    settings = replace(
        settings,
        profiles={**settings.profiles, Profile.LITE: steps},
        free_limits={models["main"].model: ModelLimits(rpd=requests)},
    )
    check = {"GrammarCheck": [CLEAN_GRAMMAR]}
    others = {
        "SimplifiedText": drafts(SOURCE_TEXT),
        "FidelityCheck": [FAITHFUL],
        "Translation": [translate_all],
    }

    outcome, main, lite, _ = run(
        settings,
        conn,
        words,
        check if used == "main" else {},
        others if used == "main" else others | check,
        remake=old.id,
        cp=cp,
    )

    assert outcome.status == "ready"
    assert ("GrammarCheck" in schemas(main)) is (used == "main")
    assert ("GrammarCheck" in schemas(lite)) is (used == "lite")
    assert db.run_models(conn, outcome.run_id)["grammar_check"] == models[used].model


def test_a_remake_can_use_main_while_lite_is_active(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
) -> None:
    add_article(conn)
    active = make_settings(LLM_PROFILE="lite")
    lite_answers = {
        "CuratorChoice": [pick_first_candidate],
        "SimplifiedText": drafts(SOURCE_TEXT),
        "GrammarCheck": [CLEAN_GRAMMAR],
        "FidelityCheck": [FAITHFUL],
        "Translation": [translate_all],
    }
    old = run(active, conn, words, {}, lite_answers, cp=cp)[0].result
    chosen = active.with_profile(Profile.MAIN)

    outcome, main, _, _ = run(
        chosen,
        conn,
        words,
        {"SimplifiedText": drafts(SOURCE_TEXT)},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        remake=old.id,
        cp=cp,
    )

    assert schemas(main) == ["SimplifiedText", "FidelityCheck", "Translation"]
    assert db.get_run(conn, outcome.run_id)["mode"] == "main"
    assert db.run_models(conn, outcome.run_id) == chosen.run_models() != active.run_models()
    assert (old.generated_in_dev_mode, outcome.result.generated_in_dev_mode) == (True, False)
    assert active.profile == "lite"


def refused(conn: sqlite3.Connection, make: Make, lesson_id: str, message: str) -> None:
    """Check that a lesson cannot be remade, and that trying leaves no run and sends nothing."""
    counts = [
        conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("runs", "llm_calls")
    ]
    with pytest.raises(RemakeError, match=message):
        make(remake=lesson_id)
    assert counts == [
        conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("runs", "llm_calls")
    ]


def test_an_outdated_or_unknown_lesson_cannot_be_remade(
    conn: sqlite3.Connection, make: Make
) -> None:
    add_article(conn)
    old = make()[0].result
    new = make(remake=old.id)[0].result

    refused(conn, make, old.id, f"outdated. Remake the newer one, {new.id}")
    refused(conn, make, "typo", "No lesson typo")
    assert make(remake=new.id)[0].status == "ready"  # the newest one can be


def test_a_book_cannot_be_remade(conn: sqlite3.Connection, make: Make) -> None:
    add_article(conn)
    lesson = make()[0].result
    book = Book(level=2, pdf_path="a.pdf", audio_path="a.mp3")
    as_book: Lesson = lesson.model_copy(update={"book": book, "target_level": None})
    db_lessons.update_lesson(conn, as_book)

    refused(conn, make, lesson.id, "shown unchanged")


def test_a_lesson_without_its_checkpoint_cannot_be_remade(
    conn: sqlite3.Connection, cp: sqlite3.Connection, make: Make
) -> None:
    add_article(conn)
    lesson = make()[0].result
    cp.execute("DELETE FROM checkpoints")

    refused(conn, make, lesson.id, "not in its checkpoint")


def test_a_remake_stays_one_when_its_old_lesson_is_gone(
    conn: sqlite3.Connection, make: Make
) -> None:
    add_article(conn)
    old = make()[0].result
    new = make(remake=old.id)[0].result

    conn.execute("DELETE FROM lessons WHERE id = ?", (old.id,))
    assert [tuple(r) for r in conn.execute("SELECT * FROM remakes")] == [(new.id, None)]

    db.delete_runs(conn, [new.id])
    assert conn.execute("SELECT COUNT(*) FROM remakes").fetchone()[0] == 0
