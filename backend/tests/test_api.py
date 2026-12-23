"""Runs started from the API: progress events, errors and how a lesson was made. With the fake
LLM and speech engine, no network."""

from __future__ import annotations

import socket
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from typer.testing import CliRunner

from digest import cli, db, db_lessons
from digest.api.jobs import KEPT_LOGS
from digest.grading.jmdict import WordDataMissing
from digest.grading.wordlist import WordList
from digest.llm.errors import RateLimited, Transient
from digest.runner import run_lock
from tests.api_helpers import ApiClient, sse, start_and_wait, stored_run, unusable_drafts
from tests.conftest import CLEAN_GRAMMAR, EASY_SENTENCE, FakeSpeech, add_article


def test_a_run_started_from_the_api_makes_todays_lesson(client: ApiClient) -> None:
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
    assert summary["id"] == run_id and summary["audio"] == "all"
    assert client.get("/api/lessons", params={"level": "N2"}).json() == []
    assert client.get(f"/api/lessons/{run_id}").json()["title"] == lesson["title"]


def test_events_stream_progress_by_node_then_the_final_status(client: ApiClient) -> None:
    run_id = start_and_wait(client)
    events = sse(client, run_id)
    assert [e["seq"] for e in events] == list(range(len(events)))
    assert events[0] == {**events[0], "type": "status", "status": "running"}
    assert events[-1] == {**events[-1], "type": "status", "status": "ready", "error": None}
    # The names are the ones the Today screen knows (frontend/src/features/today/runSteps.ts).
    assert [(e["node"], e["state"]) for e in events if e["type"] == "node"] == [
        (node, state)
        for node in (
            "curator",
            "content_check",
            "split",
            "simplifier",
            "guardrail",
            "grader",
            "fidelity",
            "translator",
            "annotate",
            "speech",
            "finalize",
        )
        for state in ("started", "done")
    ]
    # A message belongs to the node that started last.
    [split] = [e for e in events if (e["message"] or "").startswith("split:")]
    assert split["node"] == "split"

    resumed = sse(client, run_id, **{"Last-Event-ID": "2"})
    assert resumed[0]["seq"] == 3 and resumed == events[3:]


def test_a_reconnect_after_the_last_event_gets_204_so_the_browser_stops(
    client: ApiClient,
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
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "cli")
    db.update_run(conn, "cli", status="paused_quota", error="Daily request limit reached")
    [event] = sse(client, "cli")
    assert event["status"] == "paused_quota" and event["resets_at"]
    reconnect = client.get("/api/runs/cli/events", headers={"Last-Event-ID": "paused_quota"})
    assert reconnect.status_code == 204
    assert client.get("/api/runs/nope/events").status_code == 404


def test_a_reconnect_after_a_server_restart_gets_the_current_status(
    client: ApiClient, conn: sqlite3.Connection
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


def test_how_it_was_made_shows_drafts_reports_and_llm_calls(client: ApiClient) -> None:
    run_id = start_and_wait(client)
    m = client.get(f"/api/runs/{run_id}/making").json()
    assert m["lesson_id"] == run_id and m["article"]["licence"] == "CC-BY-4.0"
    assert m["curator_reason"] == "Clear single story." and m["part"] == 1
    assert m["next_node"] is None
    [draft] = m["drafts"]
    assert draft["chosen"] and draft["verdict"] == "passed"
    assert draft["grade"]["passed"] and draft["facts"]["passed"] and draft["fidelity"]["passed"]
    nodes = [c["node"] for c in m["llm_calls"]]
    assert nodes == [
        "curator",
        "content_check",
        "simplifier",
        "grammar_check",
        "fidelity_check",
        "translator",
    ]


def test_how_it_was_made_without_a_checkpoint_or_with_reports_from_an_older_graph(
    client: ApiClient, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored_run(conn, "early")
    m = client.get("/api/runs/early/making").json()
    assert m["article"] is None and m["drafts"] == [] and m["lesson_id"] is None
    assert m["next_node"] is None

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
    make_client: Callable[..., ApiClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    dev = make_client(LLM_PROFILE="lite", MAX_DAILY_REQUESTS='{"gemini-3.5-flash-lite": 0}')
    paused = start_and_wait(dev)
    assert dev.get(f"/api/runs/{paused}").json()["resumable"]

    normal = make_client()
    assert not normal.get(f"/api/runs/{paused}").json()["resumable"]
    started = normal.post("/api/runs", json={}).json()
    normal.manager.join(10)
    assert started["id"] != paused and not started["resumed"]
    assert normal.get(f"/api/runs/{started['id']}").json()["status"] == "ready"


def test_a_paused_run_reports_its_reset_and_is_resumed_by_the_next_start(
    make_client: Callable[..., ApiClient], conn: sqlite3.Connection
) -> None:
    add_article(conn)
    client = make_client()
    good = client.fakes.run_options

    def quota_used_up() -> dict[str, Any]:
        o = good()
        o["clients"]["main"].script = {"SimplifiedText": [RateLimited("day", None, "429")]}
        return o

    client.fakes.run_options = quota_used_up
    run_id = start_and_wait(client)

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "paused_quota" and run["resumable"]
    assert run["resets_at"].endswith("Z") and "Daily request limit" in run["error"]
    assert sse(client, run_id)[-1]["status"] == "paused_quota"
    # Relies on how LangGraph names its channels, so it can break with an update.
    assert client.get(f"/api/runs/{run_id}/making").json()["next_node"] == "simplifier"

    client.fakes.run_options = good  # the quota is back
    r = client.post("/api/runs", json={})
    client.manager.join(10)
    assert r.json() == {"id": run_id, "resumed": True}
    assert client.get("/api/lessons/today").json()["lesson"]["id"] == run_id
    calls = client.get(f"/api/runs/{run_id}/making").json()["llm_calls"]
    assert [(c["node"], c["outcome"]) for c in calls] == [
        ("curator", "ok"),  # not asked again
        ("content_check", "ok"),
        ("simplifier", "rate_limited_day"),
        ("simplifier", "ok"),
        ("grammar_check", "ok"),
        ("fidelity_check", "ok"),
        ("translator", "ok"),
    ]


def test_a_run_left_running_by_a_dead_process_is_interrupted_and_resumable(
    client: ApiClient, conn: sqlite3.Connection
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
    make_client: Callable[..., ApiClient], conn: sqlite3.Connection
) -> None:
    client = make_client(API_KEY_PAID="")
    r = client.post("/api/runs", json={})
    assert r.status_code == 409 and "API_KEY_PAID" in r.json()["detail"]
    assert client.get("/api/status").json()["llm_ready"] is False

    client = make_client()

    def no_words() -> WordList:
        raise WordDataMissing("jlpt_vocab.csv is missing")

    client.fakes.check_words = no_words
    r = client.post("/api/runs", json={})
    assert r.status_code == 409 and "jlpt_vocab.csv" in r.json()["detail"]

    client = make_client()
    assert client.post("/api/runs", json={"resume_run_id": "nope"}).status_code == 404


def test_a_start_after_an_article_the_model_cannot_process_picks_another(
    client: ApiClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    add_article(conn, article_id="wikinews:2")
    good = client.fakes.run_options
    client.fakes.run_options = unusable_drafts(client, speech)
    failed = start_and_wait(client)
    assert client.get(f"/api/runs/{failed}").json()["status"] == "failed"
    (bad,) = conn.execute("SELECT id FROM catalog_items WHERE status = 'failed'").fetchone()

    client.fakes.run_options = good
    r = client.post("/api/runs", json={})
    client.manager.join(10)
    assert r.json()["id"] != failed and not r.json()["resumed"]
    assert client.get("/api/lessons/today").json()["lesson"]["article_id"] != bad

    # Asked for by id, the failed run still tries its article again.
    assert start_and_wait(client, resume_run_id=failed) == failed
    assert db_lessons.get_lesson(conn, failed).article_id == bad


def test_new_run_starts_at_the_current_level_instead_of_resuming(
    client: ApiClient, conn: sqlite3.Connection, speech: FakeSpeech
) -> None:
    good = client.fakes.run_options

    def outage() -> dict[str, Any]:
        o = good()
        o["clients"]["main"].script = {"SimplifiedText": [Transient("503")] * 3}
        return o

    client.fakes.run_options = outage
    failed = start_and_wait(client)
    assert client.get(f"/api/runs/{failed}").json()["resumable"]
    client.fakes.run_options = good
    client.put("/api/settings", json={"level": "N2"})

    run_id = start_and_wait(client, new_run=True)
    run = client.get(f"/api/runs/{run_id}").json()
    assert run_id != failed and (run["status"], run["target_level"]) == ("ready", "N2")
    both = client.post("/api/runs", json={"new_run": True, "resume_run_id": failed})
    assert both.status_code == 422


def test_a_run_that_fails_before_the_graph_is_reported(client: ApiClient) -> None:
    def broken() -> WordList:
        raise ValueError("bad csv")

    client.fakes.load_words = broken
    run_id = start_and_wait(client)
    run = client.get("/api/lessons/today").json()["run"]
    assert run["id"] == run_id and run["status"] == "failed"
    assert run["error"] == "ValueError: bad csv"
    assert sse(client, run_id)[-1]["error"] == "ValueError: bad csv"


def test_a_run_whose_database_does_not_open_releases_the_lock(
    client: ApiClient, monkeypatch: pytest.MonkeyPatch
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
    client: ApiClient, words: WordList, monkeypatch: pytest.MonkeyPatch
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

    client.fakes.load_words = slow_words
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


def test_a_resumed_run_is_running_before_its_stored_status_changes(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    stored_run(conn, "retried")
    db.update_run(conn, "retried", status="failed", error="Gemini 503")
    loading, go_on = threading.Event(), threading.Event()
    load_words = client.fakes.load_words

    def slow_load() -> WordList:
        loading.set()
        go_on.wait(10)
        return load_words()

    client.fakes.load_words = slow_load
    client.post("/api/runs", json={"resume_run_id": "retried"})
    assert loading.wait(10)
    run = client.get("/api/lessons/today").json()["run"]
    go_on.set()
    client.manager.join(10)

    assert run["status"] == "running" and run["active"] and run["error"] is None
    assert client.get("/api/runs/retried").json()["status"] == "ready"


def test_only_the_newest_event_logs_are_kept(client: ApiClient, conn: sqlite3.Connection) -> None:
    for i in range(KEPT_LOGS + 1):
        stored_run(conn, f"run{i}")
    ids = [start_and_wait(client, resume_run_id=f"run{i}") for i in range(KEPT_LOGS + 1)]
    assert [client.manager.event_log(i) is not None for i in ids] == [False] + [True] * KEPT_LOGS
    # A browser that still asks for the oldest run gets its stored status.
    [event] = sse(client, ids[0])
    assert event["type"] == "status" and event["status"] == "ready"


def test_how_it_was_made_names_the_known_grammar_of_a_draft(
    client: ApiClient, conn: sqlite3.Connection
) -> None:
    db_lessons.add_known_grammar(conn, "〜ざるを得ない", start_and_wait(client))
    issue = {
        "phrase": EASY_SENTENCE[:6],
        "pattern": "〜ざるを得ない",
        "level": "N1",
        "suggestion": "〜しかない",
    }
    options = client.fakes.run_options

    def with_known_grammar() -> dict[str, Any]:
        made = options()
        check = {**CLEAN_GRAMMAR, "offending_grammar": [issue]}
        made["clients"]["lite"].script["GrammarCheck"] = [check]
        return made

    client.fakes.run_options = with_known_grammar
    add_article(conn, article_id="2")
    run_id = start_and_wait(client)
    (draft,) = client.get(f"/api/runs/{run_id}/making").json()["drafts"]
    assert draft["grade"]["passed"] and draft["grade"]["known_grammar"] == [issue]
    assert draft["grade"]["offending_grammar"] == []


@pytest.mark.parametrize(
    ("requests", "model"), [(5, "gemini-4-hydrogen"), (4, "gemini-3.5-flash-lite")]
)
def test_a_run_stores_the_model_that_checks_its_grammar(
    make_client: Callable[..., ApiClient],
    conn: sqlite3.Connection,
    tmp_path: Path,
    requests: int,
    model: str,
) -> None:
    config = tmp_path / "config.yaml"
    text = config.read_text(encoding="utf-8")
    fallback = "{model: main, fallback: lite}"
    config.write_text(
        text.replace(
            "    lite:\n      default: {model: lite}\n",
            f"    lite:\n      default: {{model: lite}}\n      grammar_check: {fallback}\n",
        ).replace("    rpd: 20\n", f"    rpd: 20\n      free: {{rpd: {requests}}}\n"),
        encoding="utf-8",
    )
    client = make_client(LLM_PROFILE="lite")
    run_id = start_and_wait(client)  # there is no article, so it ends at once
    assert db.run_models(conn, run_id)["grammar_check"] == model
