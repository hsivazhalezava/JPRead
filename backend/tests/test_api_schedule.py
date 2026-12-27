"""Unfinished runs, the scheduler and the setup check."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from digest import db, db_articles
from digest.api.app import create_app
from digest.api.jobs import Scheduler, Setup, SetupItem
from digest.config import Settings
from digest.grading.jmdict import jmdict_path
from digest.grading.wordlist import WordList
from digest.llm.errors import Transient
from tests.api_helpers import (
    DAY,
    YESTERDAY,
    ApiClient,
    paused_yesterday,
    start_and_wait,
    stored_run,
    unusable_drafts,
    use_voice,
)
from tests.conftest import FakeSpeech, add_article


def test_a_run_paused_yesterday_is_listed_and_becomes_todays_lesson(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    run_id = paused_yesterday(client, conn)
    assert client.get("/api/lessons/today").json()["run"] is None
    [unfinished] = client.get("/api/runs/unfinished").json()
    assert unfinished["title"] == "新型電車を公開"
    run = unfinished["run"]
    assert (run["id"], run["status"], run["resumable"]) == (run_id, "paused_quota", True)
    assert run["lesson_date"] == YESTERDAY

    loading, go_on = threading.Event(), threading.Event()
    load_words = client.fakes.load_words

    def slow_load() -> WordList:
        loading.set()
        go_on.wait(10)
        return load_words()

    client.fakes.load_words = slow_load
    client.post("/api/runs", json={"resume_run_id": run_id})
    assert loading.wait(10)
    while_loading = client.get("/api/lessons/today").json()["run"]
    listed = client.get("/api/runs/unfinished").json()
    go_on.set()
    client.manager.join(10)

    assert while_loading["id"] == run_id and while_loading["status"] == "running"
    assert listed == []
    today = client.get("/api/lessons/today").json()
    assert today["run"]["id"] == run_id and today["run"]["status"] == "ready"
    assert today["lesson"]["id"] == run_id and today["lesson"]["lesson_date"] == DAY.isoformat()
    assert client.get("/api/runs/unfinished").json() == []


def test_today_shows_the_run_that_changed_last(client: ApiClient, conn: sqlite3.Connection) -> None:
    for run_id, updated in (("resumed", "12:00"), ("newer", "10:00")):  # "newer" started later
        stored_run(conn, run_id)
        conn.execute(
            "UPDATE runs SET status = 'failed', updated_at = ? WHERE id = ?",
            (f"2026-12-17T{updated}:00+00:00", run_id),
        )
    assert client.get("/api/lessons/today").json()["run"]["id"] == "resumed"


def test_failed_runs_are_listed_for_two_days_and_then_kept(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    now = datetime.now(UTC)
    for run_id, age in (("new", timedelta(days=1)), ("old", timedelta(days=3))):
        stored_run(conn, run_id)
        conn.execute(
            "UPDATE runs SET status = 'failed', updated_at = ? WHERE id = ?",
            ((now - age).isoformat(timespec="seconds"), run_id),
        )
    [listed] = client.get("/api/runs/unfinished").json()
    assert listed["run"]["id"] == "new" and listed["title"] is None
    assert client.get("/api/runs/old/making").status_code == 200


def test_a_failed_run_can_continue_after_an_outage_but_not_with_a_bad_article(
    client: ApiClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    good = client.fakes.run_options

    def outage() -> dict[str, Any]:
        o = good()
        o["clients"]["main"].script = {"SimplifiedText": [Transient("503")] * 3}
        return o

    client.fakes.run_options = outage
    run_id = start_and_wait(client, lesson_date=YESTERDAY)
    [unfinished] = client.get("/api/runs/unfinished").json()
    assert unfinished["run"]["status"] == "failed" and unfinished["can_continue"]

    client.fakes.run_options = unusable_drafts(client, speech)
    start_and_wait(client, resume_run_id=run_id)
    [unfinished] = client.get("/api/runs/unfinished").json()
    assert unfinished["run"]["status"] == "failed" and not unfinished["can_continue"]


def test_a_run_whose_part_another_run_finished_is_not_listed(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    paused_yesterday(client, conn)
    db_articles.finish_part(conn, "wikinews:1", parts_done=1, parts_total=1)
    assert client.get("/api/runs/unfinished").json() == []


def scheduler(client: ApiClient, now: datetime | None = None) -> Scheduler:
    """Scheduler for the client's app, with an optional clock.

    Args:
        client: Test client.
        now: Current time.

    Returns:
        The scheduler.
    """
    ctx = client.app.state.ctx
    return Scheduler(
        ctx.settings,
        ctx.manager,
        ctx.setup,
        today=lambda: DAY,
        now=lambda: now or datetime.now(UTC),
    )


def test_schedule_starts_a_run_once_a_day(client: ApiClient) -> None:
    run_id = scheduler(client).tick()
    client.manager.join(10)
    assert run_id and client.get(f"/api/runs/{run_id}").json()["status"] == "ready"
    assert scheduler(client).tick() is None  # today's lesson exists


def test_schedule_leaves_a_failed_run_for_the_learner(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "bad")
    db.update_run(conn, "bad", status="failed", error="Transient: 503")
    assert scheduler(client).tick() is None


def test_schedule_resumes_a_quota_pause_only_after_the_reset(
    make_client: Callable[..., ApiClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    client = make_client(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 0}')
    run_id = start_and_wait(client)
    assert scheduler(client).tick() is None
    assert scheduler(client, now=datetime(2099, 1, 1, tzinfo=UTC)).tick() == run_id
    client.manager.join(10)


def test_schedule_resumes_a_spending_pause_in_the_next_month(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    db.set_setting(conn, "monthly_eur", 0)
    run_id = start_and_wait(client)
    stopped = client.get(f"/api/runs/{run_id}").json()
    assert stopped["status"] == "paused_spending" and stopped["resumable"]
    assert scheduler(client).tick() is None
    db.set_setting(conn, "monthly_eur", 5)
    assert scheduler(client, now=datetime(2099, 1, 1, tzinfo=UTC)).tick() == run_id
    client.manager.join(10)
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "ready"


def test_schedule_resumes_a_run_of_an_earlier_day_instead_of_making_a_second_lesson(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    run_id = paused_yesterday(client, conn)
    assert scheduler(client).tick() is None  # the quota has not reset: wait, do not start another
    later = datetime.now(UTC) + timedelta(days=2)
    assert scheduler(client, now=later).tick() == run_id
    client.manager.join(10)
    assert client.get("/api/lessons/today").json()["lesson"]["id"] == run_id
    assert scheduler(client, now=later).tick() is None


def test_schedule_resumes_an_interrupted_run(client: ApiClient, conn: sqlite3.Connection) -> None:
    stored_run(conn, "dead")
    assert scheduler(client).tick() == "dead"
    client.manager.join(10)
    assert client.get("/api/runs/dead").json()["status"] == "ready"
    assert client.get("/api/lessons/today").json()["lesson"]["id"] == "dead"


def test_schedule_is_off_by_default_so_starting_the_server_starts_no_run(
    client: ApiClient,
    conn: sqlite3.Connection,
    speech: FakeSpeech,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctx = client.app.state.ctx
    assert ctx.settings.schedule is False
    setup_runs: list[bool] = []
    monkeypatch.setattr(ctx.setup, "run", lambda: setup_runs.append(True))
    app = create_app(
        ctx.settings,
        manager=ctx.manager,
        setup=ctx.setup,
        today=lambda: DAY,
        speech=use_voice(speech),
        background=True,
    )
    with TestClient(app):  # runs the app's startup and shutdown
        pass
    assert setup_runs == [True]  # the downloads still run on start
    assert db.latest_run_for_date(conn, "2026-12-17") is None


def test_schedule_waits_for_setup(client: ApiClient) -> None:
    client.settings.word_list_path.unlink()
    assert scheduler(client).tick() is None


def test_setup_downloads_what_is_missing_but_never_the_word_list(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    downloaded: list[SetupItem] = []

    def download(s: Settings, item: SetupItem) -> None:
        downloaded.append(item)
        if item == "jmdict":
            raise OSError("disk full")

    setup = Setup(settings, download=download)
    assert setup.out().missing == ["wikinews", "jmdict", "scp", "word_list"]
    add_article(conn)
    setup.run()
    assert downloaded == ["jmdict"]
    assert setup.state == "failed" and "disk full" in setup.message

    path = jmdict_path(settings.downloads_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"")
    setup.run()
    assert downloaded == ["jmdict", "scp"] and setup.out().missing == ["scp", "word_list"]


def test_a_failed_setup_check_is_reported_and_not_raised(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(self: Setup) -> list[SetupItem]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(Setup, "missing", locked)
    setup = Setup(settings)
    setup.run()
    assert setup.state == "failed" and setup.message == "Setup check failed: database is locked"
