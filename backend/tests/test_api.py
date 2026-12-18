"""HTTP API, run manager and scheduler, with the fake LLM and speech engine. No network."""

from __future__ import annotations

import json
import socket
import sqlite3
import threading
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi import HTTPException
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from digest import cli, db
from digest.api.app import create_app
from digest.api.jobs import RunManager, Scheduler, Setup, SetupItem
from digest.api.routes import audio
from digest.config import Settings
from digest.grading.common import WordDataMissing, common_words_path
from digest.grading.wordlist import WordList
from digest.llm.errors import Transient
from digest.models import Sentence
from digest.runner import run_lock
from digest.tracing import Tracer
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    text_of_ratio,
    translate_all,
)

DAY = date(2026, 12, 17)
EASY = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.78), "topic_words": []}


@pytest.fixture
def api_settings(make_settings: Callable[..., Settings]) -> Callable[..., Settings]:
    """Settings without per-minute limits, so runs never wait on the real clock.

    Args:
        make_settings: Settings factory.

    Returns:
        A factory taking env overrides.
    """

    def make(**env: str) -> Settings:
        s = make_settings(**env)
        return replace(s, limits={m: replace(lim, rpm=None) for m, lim in s.limits.items()})

    return make


@pytest.fixture
def speech(settings: Settings) -> FakeSpeech:
    """Speech engine that is up. The app's speech factory sets its voice.

    Args:
        settings: Test settings.

    Returns:
        The engine.
    """
    return FakeSpeech(settings.audio_dir)


def use_voice(engine: FakeSpeech) -> Callable[[int], FakeSpeech]:
    """The app's speech factory: the shared engine, set to the requested voice.

    Args:
        engine: Speech engine.

    Returns:
        The factory.
    """

    def make(speaker: int) -> FakeSpeech:
        engine.speaker = speaker
        return engine

    return make


def fake_run_options(settings: Settings, speech: FakeSpeech) -> Callable[[], dict[str, Any]]:
    """run_lesson arguments for a run that passes first time.

    Args:
        settings: Settings.
        speech: Speech engine.

    Returns:
        A function giving fresh clients for each run.
    """

    def options() -> dict[str, Any]:
        main = FakeClient(
            "gemini",
            settings.target("main").model,
            script={"SimplifiedText": [EASY]},
            defaults={"FidelityCheck": {"issues": []}, "Translation": translate_all},
        )
        lite = FakeClient(
            "gemini",
            settings.target("lite").model,
            defaults={"CuratorChoice": pick_first_candidate, "GrammarCheck": CLEAN_GRAMMAR},
        )
        return {
            "clients": {"main": main, "lite": lite},
            "tracer": Tracer(),
            "speech": speech,
            "sleep": lambda s: None,
        }

    return options


@pytest.fixture
def make_client(
    api_settings: Callable[..., Settings], words: WordList, speech: FakeSpeech
) -> Iterator[Callable[..., TestClient]]:
    """Factory for a test client whose runs use the fake LLM.

    Args:
        api_settings: Settings factory.
        words: Word list.
        speech: Speech engine.

    Yields:
        A function taking env overrides; the client has the manager as .manager.
    """
    clients: list[TestClient] = []

    def make(**env: str) -> TestClient:
        settings = api_settings(**env)
        manager = RunManager(
            settings,
            check_words=lambda: None,
            load_words=lambda: words,
            run_options=fake_run_options(settings, speech),
        )
        for path in (settings.word_list_path, common_words_path(settings.downloads_dir)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        setup = Setup(settings, download=lambda s, item: None)
        app = create_app(
            settings,
            manager=manager,
            setup=setup,
            today=lambda: DAY,
            speech=use_voice(speech),
            background=False,
        )
        client = TestClient(app)
        client.manager = manager  # type: ignore[attr-defined]
        client.settings = settings  # type: ignore[attr-defined]
        clients.append(client)
        return client

    yield make
    for c in clients:
        c.manager.join(10)  # type: ignore[attr-defined]


@pytest.fixture
def client(make_client: Callable[..., TestClient], conn: sqlite3.Connection) -> TestClient:
    """Test client with one article to choose from.

    Args:
        make_client: Client factory.
        conn: Database connection.

    Returns:
        The client.
    """
    add_article(conn)
    return make_client()


def stored_run(conn: sqlite3.Connection, run_id: str) -> None:
    """A run row as another process leaves it: status "running", and no checkpoint.

    Args:
        conn: Database connection.
        run_id: Run id.
    """
    db.create_run(
        conn,
        run_id=run_id,
        source="wikinews",
        lesson_date=DAY.isoformat(),
        target_level="N3",
        mode="normal",
    )


def start_and_wait(client: TestClient, **body: Any) -> str:
    """Start a run through the API and wait for it to end.

    Args:
        client: Test client.
        **body: Request body.

    Returns:
        The run id.
    """
    r = client.post("/api/runs", json=body)
    assert r.status_code == 202, r.text
    client.manager.join(10)  # type: ignore[attr-defined]
    return r.json()["id"]


def sse(client: TestClient, run_id: str, **headers: str) -> list[dict]:
    """Read a run's event stream to the end.

    Args:
        client: Test client.
        run_id: Run id.
        **headers: Request headers.

    Returns:
        The events' data.
    """
    with client.stream("GET", f"/api/runs/{run_id}/events", headers=headers) as r:
        assert r.status_code == 200
        body = r.read().decode()
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def test_a_run_started_from_the_api_makes_todays_lesson(client: TestClient) -> None:
    assert client.get("/api/lessons/today").json() == {
        "date": "2026-12-17",
        "lesson": None,
        "run": None,
    }

    run_id = start_and_wait(client)

    today = client.get("/api/lessons/today").json()
    assert today["run"]["status"] == "ready" and not today["run"]["active"]
    lesson = today["lesson"]
    assert lesson["id"] == run_id and lesson["source"] == "wikinews"
    assert lesson["sentences"][0]["en"] == "Sentence 1."
    audio = client.get(lesson["sentences"][0]["audio_url"])
    assert audio.status_code == 200 and audio.content == b"RIFF"

    [summary] = client.get("/api/lessons").json()
    assert summary["id"] == run_id and summary["has_audio"]
    assert client.get("/api/lessons", params={"level": "N2"}).json() == []
    assert client.get(f"/api/lessons/{run_id}").json()["title"] == lesson["title"]


def test_events_stream_progress_by_node_then_the_final_status(client: TestClient) -> None:
    run_id = start_and_wait(client)
    events = sse(client, run_id)
    assert [e["seq"] for e in events] == list(range(len(events)))
    assert events[0] == {**events[0], "type": "status", "status": "running"}
    assert events[-1] == {**events[-1], "type": "status", "status": "ready", "error": None}
    nodes = {e["node"] for e in events if e["type"] == "progress"}
    assert {"curator", "grader", "fidelity", "translator", "speech"} <= nodes
    # An indented problem line belongs to the node above it.
    assert all(
        e["node"] for e in events if e["type"] == "progress" and e["message"].startswith(" ")
    )

    resumed = sse(client, run_id, **{"Last-Event-ID": "2"})
    assert resumed[0]["seq"] == 3 and resumed == events[3:]


def test_a_reconnect_after_the_last_event_gets_204_so_the_browser_stops(
    client: TestClient,
) -> None:
    run_id = start_and_wait(client)
    events = sse(client, run_id)
    last = str(events[-1]["seq"])
    assert (
        client.get(f"/api/runs/{run_id}/events", headers={"Last-Event-ID": last}).status_code == 204
    )
    # A reconnect that missed events still gets them.
    assert sse(client, run_id, **{"Last-Event-ID": str(int(last) - 1)}) == events[-1:]


def test_a_run_this_server_did_not_start_streams_one_status(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "cli")
    db.update_run(conn, "cli", status="paused_quota", error="Daily request limit reached")
    [event] = sse(client, "cli")
    assert event["status"] == "paused_quota" and event["resets_at"]
    reconnect = client.get("/api/runs/cli/events", headers={"Last-Event-ID": "paused_quota"})
    assert reconnect.status_code == 204
    assert client.get("/api/runs/nope/events").status_code == 404


def test_a_reconnect_after_a_server_restart_gets_the_current_status(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "dead")  # the old server sent 13 events of it and stopped
    with client.stream("GET", "/api/runs/dead/events", headers={"Last-Event-ID": "12"}) as response:
        body = response.read().decode()
    assert response.status_code == 200
    assert '"status":"interrupted"' in body and "id: interrupted" in body
    again = client.get("/api/runs/dead/events", headers={"Last-Event-ID": "interrupted"})
    assert again.status_code == 204

    # Resumed before the browser reconnects: the new log is shorter than the old one.
    assert start_and_wait(client, resume_run_id="dead") == "dead"
    assert sse(client, "dead", **{"Last-Event-ID": "500"}) == sse(client, "dead")


def test_how_it_was_made_shows_drafts_reports_and_llm_calls(client: TestClient) -> None:
    run_id = start_and_wait(client)
    m = client.get(f"/api/runs/{run_id}/making").json()
    assert m["lesson_id"] == run_id and m["article"]["licence"] == "CC-BY-4.0"
    assert m["curator_reason"] == "Clear single story." and m["part"] == 1
    [draft] = m["drafts"]
    assert draft["chosen"] and draft["verdict"] == "passed"
    assert draft["grade"]["passed"] and draft["facts"]["passed"] and draft["fidelity"]["passed"]
    nodes = [c["node"] for c in m["llm_calls"]]
    assert nodes == ["curator", "simplifier", "grammar_check", "fidelity_check", "translator"]


def test_how_it_was_made_without_a_checkpoint_or_with_reports_from_an_older_graph(
    client: TestClient, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored_run(conn, "early")
    m = client.get("/api/runs/early/making").json()
    assert m["article"] is None and m["drafts"] == [] and m["lesson_id"] is None

    old = {
        "drafts": [{"index": 1, "text": "古い。", "length_ratio": 0.8}],
        "grade_reports": [{"passed": True}],  # fields have been added since
        "fact_reports": [{"draft": 1}],
    }
    monkeypatch.setattr("digest.api.routes.checkpoint_values", lambda settings, run_id: old)
    [draft] = client.get("/api/runs/early/making").json()["drafts"]
    assert draft["text"] == "古い。" and draft["topic_words"] == []
    assert draft["grade"] is None and draft["verdict"] is None and draft["facts"] is None


def test_a_run_from_another_llm_mode_is_not_resumed_and_a_new_run_starts(
    make_client: Callable[..., TestClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    dev = make_client(LLM_MODE="dev", MAX_DAILY_REQUESTS='{"gemini-3.5-flash-lite": 0}')
    paused = start_and_wait(dev)
    assert dev.get(f"/api/runs/{paused}").json()["resumable"]

    normal = make_client()
    assert not normal.get(f"/api/runs/{paused}").json()["resumable"]
    started = normal.post("/api/runs", json={}).json()
    normal.manager.join(10)
    assert started["id"] != paused and not started["resumed"]
    assert normal.get(f"/api/runs/{started['id']}").json()["status"] == "ready"


def test_a_paused_run_reports_its_reset_and_is_resumed_by_the_next_start(
    make_client: Callable[..., TestClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    client = make_client(MAX_DAILY_REQUESTS='{"gemini-3.8-flash": 0}')
    run_id = start_and_wait(client)

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "paused_quota" and run["resumable"]
    assert run["resets_at"].endswith("Z") and "Daily request limit" in run["error"]
    assert sse(client, run_id)[-1]["status"] == "paused_quota"

    r = client.post("/api/runs", json={})
    client.manager.join(10)
    assert r.json() == {"id": run_id, "resumed": True}


def test_a_run_left_running_by_a_dead_process_is_interrupted_and_resumable(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "dead")
    run = client.get("/api/runs/dead").json()
    assert run["status"] == "interrupted" and run["resumable"] and not run["active"]

    with run_lock(client.settings.data_dir / "run.lock"):  # the CLI is running it
        run = client.get("/api/runs/dead").json()
        assert run["status"] == "running" and run["active"] and not run["resumable"]
        r = client.post("/api/runs", json={})
        assert r.status_code == 409 and "in progress" in r.json()["detail"]


def test_starting_a_run_reports_what_is_missing(
    make_client: Callable[..., TestClient], conn: sqlite3.Connection
) -> None:
    client = make_client(GEMINI_API_KEY="")
    r = client.post("/api/runs", json={})
    assert r.status_code == 409 and "GEMINI_API_KEY" in r.json()["detail"]
    assert client.get("/api/status").json()["llm_ready"] is False

    client = make_client()

    def no_words() -> WordList:
        raise WordDataMissing("jlpt_vocab.csv is missing")

    client.manager._check_words = no_words
    r = client.post("/api/runs", json={})
    assert r.status_code == 409 and "jlpt_vocab.csv" in r.json()["detail"]

    client = make_client()
    assert client.post("/api/runs", json={"resume_run_id": "nope"}).status_code == 404


def test_settings_store_the_level_and_show_the_budget(client: TestClient) -> None:
    s = client.get("/api/settings").json()
    assert s["level"] == "N3" and s["levels"] == ["N4", "N3", "N2", "N1"]
    assert s["voice"]["speaker"] == 21 and s["voice"]["credit"] == "VOICEVOX:剣崎雌雄"
    flash = next(b for b in s["budget"] if b["model"] == "gemini-3.8-flash")
    assert flash == {
        "model": "gemini-3.8-flash",
        "roles": ["main"],
        "used": 0,
        "limit": 20,
        "remaining": 20,
    }

    assert client.put("/api/settings", json={"level": "N2"}).json()["level"] == "N2"
    assert client.put("/api/settings", json={"level": "N5"}).status_code == 422
    run_id = start_and_wait(client)
    assert client.get(f"/api/runs/{run_id}").json()["target_level"] == "N2"


def test_voice_is_chosen_from_what_voicevox_offers_and_used_for_new_audio(
    client: TestClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    voice = client.get("/api/settings").json()["voice"]
    assert [(v["speaker"], v["character"]) for v in voice["available"]] == [
        (3, "ずんだもん"),
        (21, "剣崎雌雄"),
    ]

    r = client.put("/api/settings", json={"speaker": 3})
    assert (
        r.json()["voice"]["speaker"] == 3 and r.json()["voice"]["credit"] == "VOICEVOX:ずんだもん"
    )
    run_id = start_and_wait(client)
    assert (
        client.post(f"/api/lessons/{run_id}/audio").json()["voice_credit"] == "VOICEVOX:ずんだもん"
    )
    assert speech.speaker == 3

    assert client.put("/api/settings", json={"speaker": 99}).status_code == 422
    speech.up = False
    r = client.put("/api/settings", json={"speaker": 21, "level": "N2"})
    assert r.status_code == 503
    assert db.voice_speaker(conn, 0) == 3 and db.target_level(conn, "N3") == "N3"  # unchanged
    voice = client.get("/api/settings").json()["voice"]
    assert voice == {"speaker": 3, "credit": None, "available": []}


def test_generate_audio_for_a_lesson_saved_without_it(
    client: TestClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    run_id = start_and_wait(client)
    lesson = db.get_lesson(conn, run_id)
    silent = [Sentence(**{**s.model_dump(), "audio_path": None}) for s in lesson.sentences]
    db.save_lesson(conn, lesson.model_copy(update={"sentences": silent}))

    speech.up = False
    r = client.post(f"/api/lessons/{run_id}/audio")
    assert r.status_code == 503 and "connection refused" in r.json()["detail"]
    assert db.get_lesson(conn, run_id).sentences == silent

    speech.up = True
    r = client.post(f"/api/lessons/{run_id}/audio")
    assert r.status_code == 200 and all(s["audio_url"] for s in r.json()["sentences"])


def test_generate_audio_with_the_engine_down_fails_and_keeps_the_old_audio(
    client: TestClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    run_id = start_and_wait(client)
    before = db.get_lesson(conn, run_id)
    assert all(s.audio_path for s in before.sentences)

    speech.up = False
    assert client.post(f"/api/lessons/{run_id}/audio").status_code == 503
    assert db.get_lesson(conn, run_id) == before


def test_only_generated_audio_files_are_served(client: TestClient) -> None:
    audio_dir = client.settings.audio_dir
    audio_dir.mkdir(parents=True)
    name = "0" * 32 + ".wav"
    (audio_dir / name).write_bytes(b"RIFF")
    r = client.get(f"/api/audio/{name}")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    # The folder also holds the engine's queries.
    query = "0" * 32 + ".json"
    (audio_dir / query).write_text("{}", encoding="utf-8")
    assert client.get(f"/api/audio/{query}").status_code == 404
    # A path with a slash does not match the route, so ask the handler itself.
    assert client.settings.db_path.is_file()
    with pytest.raises(HTTPException) as e:
        audio("../digest.sqlite", client.app.state.ctx)
    assert e.value.status_code == 404


def unusable_drafts(client: TestClient, speech: FakeSpeech) -> Callable[[], dict[str, Any]]:
    """run_lesson arguments for a run whose drafts can never be used.

    Args:
        client: Test client.
        speech: Speech engine.

    Returns:
        A function giving fresh clients for each run.
    """
    options = fake_run_options(client.settings, speech)

    def make() -> dict[str, Any]:
        o = options()
        o["clients"]["main"].script = {"SimplifiedText": ["", ""]}  # the answer and its repair
        return o

    return make


def test_a_start_after_an_article_the_model_cannot_process_picks_another(
    client: TestClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    add_article(conn, article_id="wikinews:2")
    good = client.manager._run_options
    client.manager._run_options = unusable_drafts(client, speech)
    failed = start_and_wait(client)
    assert client.get(f"/api/runs/{failed}").json()["status"] == "failed"
    (bad,) = conn.execute("SELECT id FROM catalog_items WHERE status = 'failed'").fetchone()

    client.manager._run_options = good
    r = client.post("/api/runs", json={})
    client.manager.join(10)
    assert r.json()["id"] != failed and not r.json()["resumed"]
    assert client.get("/api/lessons/today").json()["lesson"]["article_id"] != bad

    # Asked for by id, the failed run still tries its article again.
    assert start_and_wait(client, resume_run_id=failed) == failed
    assert db.get_lesson(conn, failed).article_id == bad


def test_new_run_starts_at_the_current_level_instead_of_resuming(
    client: TestClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    good = client.manager._run_options

    def outage() -> dict[str, Any]:
        o = good()
        o["clients"]["main"].script = {"SimplifiedText": [Transient("503")] * 3}
        return o

    client.manager._run_options = outage
    failed = start_and_wait(client)
    assert client.get(f"/api/runs/{failed}").json()["resumable"]
    client.manager._run_options = good
    client.put("/api/settings", json={"level": "N2"})

    run_id = start_and_wait(client, new_run=True)
    run = client.get(f"/api/runs/{run_id}").json()
    assert run_id != failed and (run["status"], run["target_level"]) == ("ready", "N2")
    both = client.post("/api/runs", json={"new_run": True, "resume_run_id": failed})
    assert both.status_code == 422


def test_a_run_that_fails_before_the_graph_is_reported(client: TestClient) -> None:
    def broken() -> WordList:
        raise ValueError("bad csv")

    client.manager._load_words = broken
    run_id = start_and_wait(client)
    run = client.get("/api/lessons/today").json()["run"]
    assert run["id"] == run_id and run["status"] == "failed"
    assert run["error"] == "ValueError: bad csv"
    assert sse(client, run_id)[-1]["error"] == "ValueError: bad csv"


def test_a_run_whose_database_does_not_open_releases_the_lock(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    connect = db.connect

    def locked(path: Path) -> sqlite3.Connection:
        if threading.current_thread().name.startswith("run-"):
            raise sqlite3.OperationalError("database is locked")
        return connect(path)

    with monkeypatch.context() as m:
        m.setattr(db, "connect", locked)
        run_id = start_and_wait(client)
    assert client.manager.active is None
    assert "database is locked" in sse(client, run_id)[-1]["error"]

    r = client.post("/api/runs", json={})
    client.manager.join(10)
    assert r.json() == {"id": run_id, "resumed": True}  # it never got to start
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "ready"


def test_server_stops_while_a_run_streams_its_progress(
    client: TestClient, words: WordList, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: dict[str, Any] = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: given.update(kwargs))
    monkeypatch.setattr(cli, "load_settings", lambda: client.settings)
    monkeypatch.setattr(cli, "SHUTDOWN_SECONDS", 1)
    assert CliRunner().invoke(cli.app, ["serve"]).exit_code == 0

    finish = threading.Event()

    def slow_words() -> WordList:
        finish.wait(30)
        return words

    client.manager._load_words = slow_words
    run_id = client.post("/api/runs", json={}).json()["id"]
    config = uvicorn.Config(client.app, **{**given, "factory": False, "log_config": None})
    server = uvicorn.Server(config)
    before = threading.enumerate()
    try:
        with socket.create_server(("127.0.0.1", 0)) as listener:
            thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
            thread.start()
            with socket.create_connection(listener.getsockname(), timeout=5) as browser:
                request = f"GET /api/runs/{run_id}/events HTTP/1.1\r\nHost: localhost\r\n\r\n"
                browser.sendall(request.encode())
                received = b""
                while b"running" not in received:  # the first event: the stream is open
                    received += browser.recv(4096)
                server.should_exit = True  # what Ctrl+C sets
                thread.join(5)
                # A thread left behind would keep the process from exiting.
                left = [t for t in threading.enumerate() if t not in before]
                for t in left:
                    t.join(2)
                stopped = not any(t.is_alive() for t in left)
                still_running = client.manager.active == run_id
    finally:
        finish.set()
        thread.join(10)
    assert stopped and still_running


# --- scheduler and setup -------------------------------------------------------------------------


def scheduler(client: TestClient, now: datetime | None = None) -> Scheduler:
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


def test_schedule_starts_a_run_once_a_day(client: TestClient) -> None:
    run_id = scheduler(client).tick()
    client.manager.join(10)
    assert run_id and client.get(f"/api/runs/{run_id}").json()["status"] == "ready"
    assert scheduler(client).tick() is None  # today's lesson exists


def test_schedule_leaves_a_failed_run_for_the_learner(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "bad")
    db.update_run(conn, "bad", status="failed", error="Transient: 503")
    assert scheduler(client).tick() is None


def test_schedule_resumes_a_quota_pause_only_after_the_reset(
    make_client: Callable[..., TestClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    client = make_client(MAX_DAILY_REQUESTS='{"gemini-3.8-flash": 0}')
    run_id = start_and_wait(client)
    assert scheduler(client).tick() is None
    assert scheduler(client, now=datetime(2099, 1, 1, tzinfo=UTC)).tick() == run_id
    client.manager.join(10)


def test_schedule_resumes_an_interrupted_run(client: TestClient, conn: sqlite3.Connection) -> None:
    stored_run(conn, "dead")
    assert scheduler(client).tick() == "dead"
    client.manager.join(10)
    assert client.get("/api/runs/dead").json()["status"] == "ready"
    assert client.get("/api/lessons/today").json()["lesson"]["id"] == "dead"


def test_schedule_is_off_by_default_so_starting_the_server_starts_no_run(
    client: TestClient,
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


def test_schedule_waits_for_setup(client: TestClient) -> None:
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
    assert setup.out().missing == ["wikinews", "jmdict", "word_list"]
    add_article(conn)
    setup.run()
    assert downloaded == ["jmdict"]
    assert setup.state == "failed" and "disk full" in setup.message

    path = common_words_path(settings.downloads_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"")
    setup.run()
    assert downloaded == ["jmdict"] and setup.out().missing == ["word_list"]
