"""Remakes in the API: starting one, its options, and what lessons and runs say about it."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import replace

import pytest

from digest import db
from digest.config import Profile
from tests.api_helpers import (
    DAY,
    YESTERDAY,
    ApiClient,
    start_and_wait,
)
from tests.conftest import add_article


@pytest.fixture
def old_id(client: ApiClient) -> str:
    """A lesson of yesterday, made with main at N3."""
    return start_and_wait(client, lesson_date=YESTERDAY)


def runs(conn: sqlite3.Connection) -> int:
    """How many runs are stored."""
    return conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]


def test_a_lesson_is_remade_at_another_level_and_both_versions_say_so(
    client: ApiClient, conn: sqlite3.Connection, old_id: str
) -> None:
    db.set_setting(conn, "level", "N4")  # not used by a remake

    new_id = start_and_wait(client, remake_lesson_id=old_id, level="N2")

    new, old = (client.get(f"/api/lessons/{i}").json() for i in (new_id, old_id))
    assert (new["target_level"], new["lesson_date"]) == ("N2", DAY.isoformat())
    assert new["source_text"] == old["source_text"]
    assert (new["is_remake"], new["newer_id"]) == (True, None)
    assert (old["is_remake"], old["newer_id"]) == (False, new_id)
    listed = {x["id"]: (x["is_remake"], x["newer_id"]) for x in client.get("/api/lessons").json()}
    assert listed == {new_id: (True, None), old_id: (False, new_id)}
    # A filter that hides the newer lesson does not change that.
    [only] = client.get("/api/lessons?level=N3").json()
    assert (only["id"], only["newer_id"]) == (old_id, new_id)

    run = client.get(f"/api/runs/{new_id}").json()
    assert (run["is_remake"], run["remade_from_id"]) == (True, old_id)
    assert run["remade_from_date"] == YESTERDAY
    first = client.get(f"/api/runs/{old_id}").json()
    assert (first["is_remake"], first["remade_from_id"]) == (False, None)

    client.delete(f"/api/lessons/{old_id}")
    run = client.get(f"/api/runs/{new_id}").json()
    assert (run["is_remake"], run["remade_from_id"]) == (True, None)
    assert run["remade_from_date"] is None
    assert client.get(f"/api/lessons/{new_id}").json()["is_remake"]


def test_a_remake_defaults_to_the_level_of_its_lesson_and_the_profile_in_use(
    client: ApiClient, conn: sqlite3.Connection, old_id: str
) -> None:
    db.set_setting(conn, "level", "N4")
    run = client.get(f"/api/runs/{start_and_wait(client, remake_lesson_id=old_id)}").json()
    assert (run["status"], run["target_level"], run["mode"]) == ("ready", "N3", "main")


def test_a_remake_can_use_the_profile_that_is_not_in_use(
    make_client: Callable[..., ApiClient], old_id: str
) -> None:
    lite = make_client(LLM_PROFILE="lite")
    run_id = start_and_wait(lite, remake_lesson_id=old_id, profile="main")
    run = lite.get(f"/api/runs/{run_id}").json()
    assert (run["status"], run["mode"]) == ("ready", "main")


@pytest.mark.parametrize("choice", [{}, {"level": "N2"}, {"level": "N2", "profile": "main"}])
def test_an_outdated_lesson_or_a_book_starts_no_run(
    client: ApiClient,
    conn: sqlite3.Connection,
    old_id: str,
    book_files: dict[str, bytes],
    choice: dict[str, str],
) -> None:
    start_and_wait(client, remake_lesson_id=old_id)
    book = start_and_wait(client, source="tadoku")
    before = runs(conn)
    for lesson_id, message in ((old_id, "outdated"), (book, "Tadoku book")):
        refused = client.post("/api/runs", json={"remake_lesson_id": lesson_id, **choice})
        client.manager.join(10)
        assert refused.status_code == 409 and message in refused.json()["detail"]
    assert runs(conn) == before


def test_a_profile_that_is_not_set_up_is_refused_and_has_no_models(
    make_client: Callable[..., ApiClient], conn: sqlite3.Connection, old_id: str
) -> None:
    client = make_client(LLM_PROFILE="lite")
    lite_only = {Profile.LITE: client.settings.profiles[Profile.LITE]}
    settings = replace(client.settings, profiles=lite_only)
    client.manager.settings = client.app.state.ctx.settings = settings
    before = runs(conn)

    body = {"remake_lesson_id": old_id, "profile": "main"}
    refused = client.post("/api/runs", json=body)
    options = client.get(f"/api/lessons/{old_id}/remake").json()

    assert refused.status_code == 409 and "main profile is not set up" in refused.json()["detail"]
    assert runs(conn) == before
    [main] = [p for p in options["profiles"] if p["profile"] == "main"]
    assert main["models"] == {} and "main profile is not set up" in main["error"]


def test_what_cannot_be_remade_starts_no_run(
    client: ApiClient,
    make_client: Callable[..., ApiClient],
    conn: sqlite3.Connection,
    old_id: str,
) -> None:
    before = runs(conn)
    assert client.post("/api/runs", json={"remake_lesson_id": "nope"}).status_code == 404

    add_article(conn, article_id="wikinews:2")
    other = start_and_wait(client, new_run=True)
    no_key = make_client(LLM_PROFILE="lite", API_KEY_PAID="")
    body = {"remake_lesson_id": other, "profile": "main"}
    refused = no_key.post("/api/runs", json=body)
    assert refused.status_code == 409 and "API_KEY_PAID is not set" in refused.json()["detail"]
    client.settings.checkpoint_path.unlink()
    lost = client.post("/api/runs", json={"remake_lesson_id": other})
    options = client.get(f"/api/lessons/{other}/remake")
    for answer in (lost, options):
        assert answer.status_code == 409 and "not in its checkpoint" in answer.json()["detail"]
    assert runs(conn) == before + 1

    # The lock is free again after each refusal.
    add_article(conn, article_id="wikinews:3")
    assert start_and_wait(client, new_run=True)


@pytest.mark.parametrize(
    "body",
    [
        {"level": "N2"},
        {"profile": "main"},
        {"remake_lesson_id": "a", "new_run": True},
        {"remake_lesson_id": "a", "resume_run_id": "b"},
        {"remake_lesson_id": "a", "source": "wikinews"},
        {"remake_lesson_id": "a", "level": "N5"},
    ],
)
def test_choices_that_do_not_go_together_are_refused(
    client: ApiClient, body: dict[str, object]
) -> None:
    assert client.post("/api/runs", json=body).status_code == 422


def test_the_options_show_the_models_of_the_lesson_and_of_both_profiles(
    make_client: Callable[..., ApiClient], old_id: str
) -> None:
    lite = make_client(LLM_PROFILE="lite", API_KEY_PAID="")

    options = lite.get(f"/api/lessons/{old_id}/remake").json()

    big, small = "gemini-4-hydrogen", "gemini-3.5-flash-lite"
    main = {
        "simplifier": big,
        "grammar_check": small,
        "fidelity_check": big,
        "translator": big,
    }
    assert (options["level"], options["levels"]) == ("N3", ["N4", "N3", "N2", "N1"])
    assert (options["made_with_profile"], options["made_with"]) == ("main", main)
    assert options["profile"] == "lite"
    profiles = {p["profile"]: p for p in options["profiles"]}
    assert profiles["lite"]["models"] == dict.fromkeys(main, small)
    assert profiles["lite"]["error"] is None
    assert profiles["main"]["models"] == main
    assert "API_KEY_PAID is not set" in profiles["main"]["error"]


def test_a_book_and_an_outdated_lesson_have_no_options(
    client: ApiClient, old_id: str, book_files: dict[str, bytes]
) -> None:
    start_and_wait(client, remake_lesson_id=old_id)
    book = start_and_wait(client, source="tadoku")
    assert client.get(f"/api/lessons/{old_id}/remake").status_code == 409
    assert client.get(f"/api/lessons/{book}/remake").status_code == 409
    assert client.get("/api/lessons/nope/remake").status_code == 404
