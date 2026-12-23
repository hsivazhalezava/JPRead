"""Runs: how they stop, are recorded and resume, and the lock shared by the CLI and the server."""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

from digest import db
from digest.config import ModelLimits, Profile, Settings, StepModel
from digest.grading.wordlist import WordList
from digest.graph.deps import Deps
from digest.graph.nodes.annotate import annotate
from digest.graph.state import LessonState
from digest.llm.errors import RateLimited, Transient
from digest.runner import (
    ResumeError,
    RunLocked,
    connect_checkpoints,
    lock_held,
    run_lock,
    settings_for_new_run,
)
from digest.tracing import Tracer
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    FAITHFUL,
    SOURCE_TEXT,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    text_of_ratio,
    translate_all,
)
from tests.graph_helpers import EASY, run

# --- lock ---------------------------------------------------------------------------------------


def test_a_start_waits_out_a_brief_lock_check(tmp_path: Path) -> None:
    path = tmp_path / "run.lock"
    held = threading.Event()

    def check_briefly() -> None:  # what lock_held does, but slower
        with run_lock(path, wait=0):
            held.set()
            time.sleep(0.2)

    checker = threading.Thread(target=check_briefly)
    checker.start()
    held.wait()
    with run_lock(path, wait=2):
        assert lock_held(path) is True
    checker.join()
    assert lock_held(path) is False


def test_a_running_generation_is_still_refused(tmp_path: Path) -> None:
    path = tmp_path / "run.lock"
    with run_lock(path):
        started = time.monotonic()
        with pytest.raises(RunLocked), run_lock(path, wait=0.2):
            pass
        assert time.monotonic() - started >= 0.2
        lock_check = time.monotonic()
        assert lock_held(path) is True
        assert time.monotonic() - lock_check < 0.1  # the check does not wait


# --- stopping and resuming ----------------------------------------------------------------------


def test_quota_pause_then_resume_without_repeating_finished_calls(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    outcome, main, lite, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [RateLimited("day", None, "429 per day")]},
        {"CuratorChoice": [pick_first_candidate]},
        cp=cp,
    )
    assert outcome.status == "paused_quota"
    assert db.get_run(conn, outcome.run_id)["status"] == "paused_quota"
    assert outcome.paused.resets_at is not None

    resumed, main2, lite2, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},  # no CuratorChoice: the curator must not run again
        resume=outcome.run_id,
        cp=cp,
    )
    assert resumed.status == "ready" and resumed.run_id == outcome.run_id
    assert [c[0] for c in lite2.calls] == ["GrammarCheck"]
    curator_calls = conn.execute("SELECT COUNT(*) FROM llm_calls WHERE node = 'curator'")
    assert curator_calls.fetchone()[0] == 1


def test_no_candidates_fails_the_run(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    outcome, _, _, _ = run(settings, conn, words, {}, {})
    assert outcome.status == "failed" and "digest import wikinews" in outcome.error
    assert db.get_run(conn, outcome.run_id)["status"] == "failed"


def test_failed_run_resumes_from_checkpoint(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    failed, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [Transient("503") for _ in range(3)]},
        {"CuratorChoice": [pick_first_candidate]},
        cp=cp,
    )
    assert failed.status == "failed" and "503" in failed.error
    resumed, _, lite, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        resume=failed.run_id,
        cp=cp,
    )
    assert resumed.status == "ready"
    assert "CuratorChoice" not in [c[0] for c in lite.calls]


def types_in(value: object) -> set[type]:
    """Every type in a nested value.

    Args:
        value: JSON-like value.

    Returns:
        The exact types, so a StrEnum member does not pass for a str.
    """
    if type(value) is dict:
        return {dict}.union(*map(types_in, value), *map(types_in, value.values()))
    if type(value) is list:
        return {list}.union(*map(types_in, value))
    return {type(value)}


def test_checkpointer_does_not_turn_on_wal(tmp_path: Path) -> None:
    path = tmp_path / "checkpoints.sqlite"
    with closing(sqlite3.connect(path)) as old:
        SqliteSaver(old).setup()
        assert old.execute("PRAGMA journal_mode").fetchone() == ("wal",)

    with closing(connect_checkpoints(path)) as conn:
        SqliteSaver(conn).setup()

    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone() == ("delete",)


def test_checkpoints_hold_plain_json(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    states: list[dict] = []
    for main in ({"SimplifiedText": [EASY]}, {"SimplifiedText": [RateLimited("day", None, "")]}):
        lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
        add_article(conn, article_id=f"wikinews:{len(states)}")
        outcome, _, _, _ = run(settings, conn, words, main, lite, cp=cp)
        saved = SqliteSaver(cp).list({"configurable": {"thread_id": outcome.run_id}})
        states += [c.checkpoint["channel_values"] for c in saved]
    assert any(state.get("status") == "ready" for state in states)
    plain = {dict, list, str, int, float, bool, type(None)}
    fields = LessonState.__annotations__
    stored = [{k: v for k, v in state.items() if k in fields} for state in states]
    assert types_in(stored) <= plain


def pause_at_simplifier(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> str:
    """Start a run that pauses on quota before the first draft.

    Args:
        settings: Test settings.
        conn: Database connection.
        words: Word list.
        cp: Checkpoint connection.

    Returns:
        The run id.
    """
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [RateLimited("day", None, "429 per day")]},
        {"CuratorChoice": [pick_first_candidate]},
        cp=cp,
    )
    assert outcome.status == "paused_quota"
    return outcome.run_id


def test_article_the_model_cannot_process_does_not_block_new_runs(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn, article_id="wikinews:1")
    add_article(conn, article_id="wikinews:2")
    failed, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": ["", ""]},  # unusable answer and repair
        {"CuratorChoice": [pick_first_candidate]},
        cp=cp,
    )
    assert failed.status == "failed"
    (bad_id,) = conn.execute("SELECT id FROM catalog_items WHERE status = 'failed'").fetchone()

    lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    after, _, _, _ = run(settings, conn, words, {"SimplifiedText": [EASY]}, lite)
    assert after.status == "ready" and after.result.article_id != bad_id

    retried, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        resume=failed.run_id,
        cp=cp,
    )
    assert retried.result.article_id == bad_id
    assert db.get_catalog_item(conn, bad_id).status == "used"


def test_outage_does_not_mark_the_article_failed(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [Transient("503") for _ in range(3)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    assert outcome.status == "failed"
    assert db.get_catalog_item(conn, "wikinews:1").status == "in_progress"


def test_resume_is_refused_when_newer_runs_finished_the_part(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn, text="\n\n".join(SOURCE_TEXT for _ in range(8)))  # 2 parts
    old = pause_at_simplifier(settings, conn, words, cp)
    part = {"text": text_of_ratio(EASY_SENTENCE, "\n\n".join([SOURCE_TEXT] * 4), 0.78)}
    newer, _, _, _ = run(
        settings, conn, words, {"SimplifiedText": [part]}, {"GrammarCheck": [CLEAN_GRAMMAR]}
    )
    assert newer.result.part == 1

    with pytest.raises(ResumeError, match="finished by another run"):
        run(settings, conn, words, {}, {}, resume=old, cp=cp)
    item = db.get_catalog_item(conn, "wikinews:1")
    assert (item.status, item.parts_done) == ("in_progress", 1)


def test_ctrl_c_is_recorded_and_the_run_resumes(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    def interrupt(*args: object) -> None:
        raise KeyboardInterrupt

    add_article(conn)
    with pytest.raises(KeyboardInterrupt):
        run(
            settings,
            conn,
            words,
            {"SimplifiedText": [interrupt]},
            {"CuratorChoice": [pick_first_candidate]},
            cp=cp,
        )
    (run_id, status) = conn.execute("SELECT id, status FROM runs").fetchone()
    assert status == "interrupted"
    resumed, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        resume=run_id,
        cp=cp,
    )
    assert resumed.status == "ready"
    assert messages[0] == f"Run {run_id}"  # shown before any work, so it is known if interrupted


def test_spending_limit_pauses_and_a_higher_one_lets_the_run_continue(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    # Enough for the small requests of the lite model, not for the simplifier.
    db.set_setting(conn, "monthly_eur", 0.2)
    paused, main, _, _ = run(
        settings, conn, words, {}, {"CuratorChoice": [pick_first_candidate]}, cp=cp
    )
    assert paused.status == "paused_spending" and main.calls == []
    assert "of 0.20 EUR" in db.get_run(conn, paused.run_id)["error"]

    db.set_setting(conn, "monthly_eur", 5)
    resumed, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
        resume=paused.run_id,
        cp=cp,
    )
    assert resumed.status == "ready"


def test_resume_with_other_models_is_refused(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
) -> None:
    add_article(conn)
    paused = pause_at_simplifier(make_settings(), conn, words, cp)
    with pytest.raises(ResumeError, match="started with other models"):
        run(make_settings(LLM_PROFILE="lite"), conn, words, {}, {}, resume=paused, cp=cp)
    assert db.get_run(conn, paused)["status"] == "paused_quota"


def test_resuming_a_finished_run_returns_its_lesson(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    done, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
        cp=cp,
    )
    db.update_run(conn, done.run_id, status="running")  # died before recording "ready"
    resumed, _, _, _ = run(settings, conn, words, {}, {}, resume=done.run_id, cp=cp)
    assert resumed.result == done.result


def test_run_that_died_inside_finalize_can_be_resumed(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    def crash(*args: object) -> None:
        raise RuntimeError("killed")

    add_article(conn)
    lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    with pytest.MonkeyPatch.context() as mp, pytest.raises(RuntimeError, match="killed"):
        mp.setattr(Tracer, "score", crash)  # after finalize has updated the catalog
        run(settings, conn, words, {"SimplifiedText": [EASY]}, lite, cp=cp)
    (run_id,) = conn.execute("SELECT id FROM runs").fetchone()
    assert db.get_catalog_item(conn, "wikinews:1").status == "used"
    resumed, _, _, _ = run(settings, conn, words, {}, {}, resume=run_id, cp=cp)
    assert resumed.status == "ready" and resumed.result.text == EASY["text"]


@pytest.mark.parametrize("stop_in", ["Translation", "speech"])
def test_stopped_run_resumes_without_repeating_llm_calls(
    stop_in: str,
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
) -> None:
    def interrupt(*args: object) -> None:
        raise KeyboardInterrupt

    add_article(conn)
    main_script: dict[str, list[object]] = {"SimplifiedText": [EASY]}
    down = FakeSpeech(settings.audio_dir)
    if stop_in == "Translation":
        main_script["Translation"] = [interrupt]
    else:
        down.speak = interrupt
    with pytest.raises(KeyboardInterrupt):
        run(
            settings,
            conn,
            words,
            main_script,
            {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
            cp=cp,
            speech=down,
        )
    (run_id,) = conn.execute("SELECT id FROM runs").fetchone()
    before = conn.execute("SELECT node FROM llm_calls ORDER BY id").fetchall()

    speech = FakeSpeech(settings.audio_dir)
    resumed, main, lite, _ = run(settings, conn, words, {}, {}, resume=run_id, cp=cp, speech=speech)
    assert resumed.status == "ready"
    after = [r["node"] for r in conn.execute("SELECT node FROM llm_calls ORDER BY id")]
    new_calls = after[len(before) :]
    assert new_calls == (["translator"] if stop_in == "Translation" else [])
    assert lite.calls == []
    assert all(s.audio_path for s in resumed.result.sentences)


def test_run_annotated_before_there_were_examples_resumes(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    def old_annotate(state: LessonState, deps: Deps) -> dict:
        update = annotate(state, deps)
        del update["grammar_notes"]
        return update

    def interrupt(*args: object) -> None:
        raise KeyboardInterrupt

    add_article(conn)
    speech = FakeSpeech(settings.audio_dir)
    speech.speak = interrupt
    lite = {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]}
    with pytest.MonkeyPatch.context() as mp, pytest.raises(KeyboardInterrupt):
        mp.setattr("digest.graph.build.annotate", old_annotate)
        run(settings, conn, words, {"SimplifiedText": [EASY]}, lite, cp=cp, speech=speech)
    (run_id,) = conn.execute("SELECT id FROM runs").fetchone()
    resumed, _, _, _ = run(settings, conn, words, {}, {}, resume=run_id, cp=cp)
    (note,) = resumed.result.grammar_notes
    assert note.pattern == "が" and note.examples == []


# --- fallback -----------------------------------------------------------------------------------


def with_grammar_fallback(settings: Settings, requests: int) -> Settings:
    """Settings of lite, where the main model checks the grammar and lite is its fallback.

    Args:
        settings: Settings of the lite profile.
        requests: Daily limit of the main model on the free key.

    Returns:
        The changed settings.
    """
    main, lite = settings.models["main"], settings.models["lite"]
    steps = settings.profiles[Profile.LITE] | {"grammar_check": StepModel(main, None, lite)}
    return replace(
        settings,
        profiles={**settings.profiles, Profile.LITE: steps},
        free_limits={main.model: ModelLimits(rpd=requests)},
    )


@pytest.mark.parametrize(
    ("at_start", "at_resume", "used"),
    # A lesson can need 5 requests: 3 drafts and 2 repairs.
    [(5, 4, "main"), (4, 20, "lite")],
)
def test_the_grammar_check_keeps_the_model_chosen_at_the_start(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
    at_start: int,
    at_resume: int,
    used: str,
) -> None:
    add_article(conn)
    settings = make_settings(LLM_PROFILE="lite")
    pause = {
        "CuratorChoice": [pick_first_candidate],
        "SimplifiedText": [RateLimited("day", None, "429")],
    }
    paused, _, _, _ = run(with_grammar_fallback(settings, at_start), conn, words, {}, pause, cp=cp)
    assert paused.status == "paused_quota"
    assert db.run_models(conn, paused.run_id)["grammar_check"] == settings.models[used].model

    check = {"GrammarCheck": [CLEAN_GRAMMAR]}
    others = {
        "SimplifiedText": [EASY],
        "FidelityCheck": [FAITHFUL],
        "Translation": [translate_all],
    }
    resumed, main, lite, _ = run(
        with_grammar_fallback(settings, at_resume),
        conn,
        words,
        check if used == "main" else {},
        others if used == "main" else others | check,
        resume=paused.run_id,
        cp=cp,
    )
    assert resumed.status == "ready"
    assert ("GrammarCheck" in [c[0] for c in main.calls]) is (used == "main")
    assert ("GrammarCheck" in [c[0] for c in lite.calls]) is (used == "lite")


def test_main_never_uses_a_fallback(
    make_settings: Callable[..., Settings], conn: sqlite3.Connection
) -> None:
    lite = with_grammar_fallback(make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 1}'), 1)
    main = replace(lite, profile=Profile.MAIN)
    assert settings_for_new_run(main, conn).run_models() == main.run_models()
