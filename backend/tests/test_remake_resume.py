"""Remakes that stopped: resuming them, and keeping them apart from today's lesson. No network."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from digest import db, db_articles, db_lessons
from digest.api.jobs import Scheduler
from digest.config import Profile, Settings
from digest.grading.wordlist import WordList
from digest.llm.errors import RateLimited
from digest.models import Lesson
from digest.runner import ResumeError, RunOutcome, connect_checkpoints
from tests.api_helpers import DAY, ApiClient, start_and_wait
from tests.conftest import (
    CLEAN_GRAMMAR,
    FAITHFUL,
    SOURCE_TEXT,
    FakeClient,
    add_article,
    pick_first_candidate,
    translate_all,
)
from tests.graph_helpers import run
from tests.test_remake import catalog, drafts, schemas

NEXT_DAY = date(2026, 12, 18)
QUOTA_USED_UP = RateLimited("day", None, "429")
Resume = Callable[..., tuple[RunOutcome, FakeClient, FakeClient, list[str]]]


@pytest.fixture
def old(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> Lesson:
    """A saved lesson, made with main."""
    add_article(conn)
    curator = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    return run(settings, conn, words, {"SimplifiedText": drafts(SOURCE_TEXT)}, curator, cp=cp)[
        0
    ].result


@pytest.fixture
def resume(conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection) -> Resume:
    """Resumes a remake with main on the next day. Neither client has an answer for the curator."""

    def resume_(settings: Settings, run_id: str) -> tuple:
        script = {"SimplifiedText": drafts(SOURCE_TEXT)}
        check = {"GrammarCheck": [CLEAN_GRAMMAR]}
        return run(settings, conn, words, script, check, resume=run_id, cp=cp, day=NEXT_DAY)

    return resume_


@pytest.mark.parametrize("active", ["main", "lite"])
def test_a_paused_remake_goes_on_with_its_own_profile_on_a_later_day(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
    old: Lesson,
    resume: Resume,
    active: str,
) -> None:
    settings = make_settings(LLM_PROFILE=active)
    pause = {"SimplifiedText": [QUOTA_USED_UP]}
    chosen = settings.with_profile(Profile.MAIN)
    paused = run(chosen, conn, words, pause, {}, remake=old.id, level="N2", cp=cp)[0]
    assert paused.status == "paused_quota"
    before = catalog(conn)

    outcome, main, _, _ = resume(settings, paused.run_id)

    new = outcome.result
    assert (outcome.status, new.id) == ("ready", paused.run_id)
    assert schemas(main) == ["SimplifiedText", "FidelityCheck", "Translation"]
    assert not new.generated_in_dev_mode
    assert (new.target_level, new.lesson_date) == ("N2", NEXT_DAY)
    assert db_lessons.newer_lesson(conn, old.id) == new.id
    assert catalog(conn) == before


def test_a_remake_started_with_lite_goes_on_with_lite_while_main_is_active(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
    old: Lesson,
) -> None:
    lite_settings = settings.with_profile(Profile.LITE)
    pause = {"SimplifiedText": [QUOTA_USED_UP]}
    paused = run(lite_settings, conn, words, {}, pause, remake=old.id, cp=cp)[0]
    assert (paused.status, settings.profile) == ("paused_quota", "main")
    answers = {
        "SimplifiedText": drafts(SOURCE_TEXT),
        "GrammarCheck": [CLEAN_GRAMMAR],
        "FidelityCheck": [FAITHFUL],
        "Translation": [translate_all],
    }

    outcome, main, _, _ = run(settings, conn, words, {}, answers, resume=paused.run_id, cp=cp)

    assert outcome.status == "ready" and outcome.result.generated_in_dev_mode
    assert schemas(main) == []
    modes = conn.execute("SELECT DISTINCT mode FROM llm_calls WHERE run_id = ?", (paused.run_id,))
    assert [row["mode"] for row in modes] == ["lite"]


def stored_remake(conn: sqlite3.Connection, settings: Settings, lesson_id: str) -> str:
    """A remake as a process leaves it that ends before the first checkpoint."""
    db.create_run(
        conn,
        run_id="early",
        source="wikinews",
        lesson_date=DAY.isoformat(),
        target_level="N2",
        mode=settings.profile,
        models=settings.run_models(),
        remake_of=lesson_id,
    )
    return "early"


def test_a_remake_that_stopped_before_its_first_checkpoint_is_still_a_remake(
    settings: Settings, conn: sqlite3.Connection, old: Lesson, resume: Resume
) -> None:
    before = catalog(conn)
    run_id = stored_remake(conn, settings, old.id)

    outcome, _, lite, _ = resume(settings, run_id)

    assert outcome.result.source_text == old.source_text
    assert schemas(lite) == ["GrammarCheck"]
    assert catalog(conn) == before


def test_a_remake_is_not_resumed_after_the_models_of_its_profile_changed(
    settings: Settings, conn: sqlite3.Connection, old: Lesson, resume: Resume
) -> None:
    run_id = stored_remake(conn, settings, old.id)
    lite_only = settings.profiles[Profile.LITE]
    changed = replace(settings, profiles={Profile.MAIN: lite_only, Profile.LITE: lite_only})
    not_set_up = replace(settings, profile=Profile.LITE, profiles={Profile.LITE: lite_only})
    for now in (changed, not_set_up):
        with pytest.raises(ResumeError, match="models of the main profile were changed"):
            resume(now, run_id)


# --- the app ------------------------------------------------------------------------------------


def stop_remake(client: ApiClient, conn: sqlite3.Connection, words: WordList) -> tuple[str, str]:
    """Make today's lesson, then a remake of it that pauses.

    Returns:
        The ids of the lesson and of the remake.
    """
    lesson_id = start_and_wait(client)
    main = client.settings.with_profile(Profile.MAIN)
    with closing(connect_checkpoints(client.settings.checkpoint_path)) as cp:
        pause = {"SimplifiedText": [QUOTA_USED_UP]}
        outcome = run(main, conn, words, pause, {}, remake=lesson_id, cp=cp, day=DAY)[0]
    assert outcome.status == "paused_quota"
    return lesson_id, outcome.run_id


@pytest.mark.parametrize("status", ["paused_quota", "interrupted", "failed"])
def test_a_stopped_remake_waits_in_the_library_and_not_on_today(
    client: ApiClient, conn: sqlite3.Connection, words: WordList, status: str
) -> None:
    lesson_id, remake = stop_remake(client, conn, words)
    db.update_run(conn, remake, status=status)

    today = client.get("/api/lessons/today").json()
    assert (today["run"]["id"], today["lesson"]["id"]) == (lesson_id, lesson_id)
    [listed] = client.get("/api/runs/unfinished").json()
    assert (listed["run"]["id"], listed["run"]["status"]) == (remake, status)
    assert (listed["title"], listed["can_continue"]) == ("新型電車を公開", True)

    # "Make today's lesson" starts one from another text.
    add_article(conn, article_id="wikinews:2")
    started = client.post("/api/runs", json={}).json()
    client.manager.join(10)
    assert started["id"] != remake and not started["resumed"]
    assert db.get_run(conn, started["id"])["article_id"] == "wikinews:2"
    assert client.get(f"/api/runs/{remake}").json()["status"] == status


def test_a_stopped_remake_has_the_title_of_its_lesson_before_its_first_checkpoint(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    stored_remake(conn, client.settings, start_and_wait(client))
    [listed] = client.get("/api/runs/unfinished").json()
    assert (listed["run"]["status"], listed["title"]) == ("interrupted", "新型電車を公開")
    assert listed["can_continue"]


def test_a_remake_can_continue_although_a_later_part_of_its_text_was_given_up(
    client: ApiClient, conn: sqlite3.Connection, words: WordList
) -> None:
    stop_remake(client, conn, words)
    conn.execute("UPDATE catalog_items SET status = 'failed'")
    [listed] = client.get("/api/runs/unfinished").json()
    assert listed["can_continue"]


def test_today_shows_a_resumed_remake_while_it_runs_and_then_its_lesson(
    client: ApiClient, conn: sqlite3.Connection, words: WordList
) -> None:
    lesson_id, remake = stop_remake(client, conn, words)
    # A test makes both within a second, which is as exact as created_at is.
    conn.execute(
        "UPDATE lessons SET created_at = '2026-12-17T08:00:00+00:00' WHERE id = ?", (lesson_id,)
    )
    loading, go_on = threading.Event(), threading.Event()

    def slow_load() -> WordList:
        loading.set()
        go_on.wait(10)
        return words

    client.fakes.load_words = slow_load
    assert client.post("/api/runs", json={"resume_run_id": remake}).status_code == 202
    assert loading.wait(10)
    running = client.get("/api/lessons/today").json()["run"]
    go_on.set()
    client.manager.join(10)

    assert (running["id"], running["status"]) == (remake, "running")
    today = client.get("/api/lessons/today").json()
    assert (today["run"]["id"], today["lesson"]["id"]) == (remake, remake)
    assert client.get("/api/runs/unfinished").json() == []


def test_a_remake_with_main_needs_its_key_to_go_on_while_lite_is_active(
    client: ApiClient,
    make_client: Callable[..., ApiClient],
    conn: sqlite3.Connection,
    words: WordList,
) -> None:
    _, remake = stop_remake(client, conn, words)

    no_key = make_client(LLM_PROFILE="lite", API_KEY_PAID="")
    refused = no_key.post("/api/runs", json={"resume_run_id": remake})
    assert refused.status_code == 409 and "API_KEY_PAID is not set" in refused.json()["detail"]

    lite = make_client(LLM_PROFILE="lite")
    assert lite.get(f"/api/runs/{remake}").json()["resumable"]
    assert start_and_wait(lite, resume_run_id=remake) == remake
    assert lite.get(f"/api/runs/{remake}").json()["status"] == "ready"
    assert not lite.get(f"/api/lessons/{remake}").json()["generated_in_dev_mode"]


@pytest.mark.parametrize("status", ["paused_quota", "interrupted", "failed"])
def test_the_scheduler_makes_todays_lesson_and_leaves_a_stopped_remake_alone(
    client: ApiClient, conn: sqlite3.Connection, words: WordList, status: str
) -> None:
    lesson_id, remake = stop_remake(client, conn, words)
    db.update_run(conn, remake, status=status)
    # The lesson is from an earlier day, and the remake was tried today.
    conn.execute("UPDATE lessons SET lesson_date = '2026-12-10' WHERE id = ?", (lesson_id,))
    conn.execute("UPDATE runs SET lesson_date = '2026-12-10' WHERE id = ?", (lesson_id,))
    add_article(conn, article_id="wikinews:2")
    ctx = client.app.state.ctx
    later = datetime(2099, 1, 1, tzinfo=UTC)  # after any limit has reset
    schedule = Scheduler(ctx.settings, ctx.manager, ctx.setup, today=lambda: DAY, now=lambda: later)

    started = schedule.tick()
    client.manager.join(10)

    assert started not in (None, remake)
    assert db_articles.get_catalog_item(conn, "wikinews:2").status == "used"
    assert db.get_run(conn, remake)["status"] == status
