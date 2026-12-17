"""Graph tests with a fake LLM for every M1 branch (SPEC section 14). No network."""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from digest import db
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.graph.deps import Deps
from digest.graph.state import LessonState
from digest.llm.errors import RateLimited, Transient
from digest.models import Licence
from digest.runner import ResumeError, RunOutcome, run_lesson
from digest.text import char_count
from digest.tracing import Tracer
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    HARD_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    add_article,
    pick_first_candidate,
    text_of_ratio,
)

EASY = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.78), "topic_words": []}
HARD = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + HARD_SENTENCE, "topic_words": []}


def run(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    main_script: dict[str, list[object]],
    lite_script: dict[str, list[object]],
    *,
    level: str = "N3",
    resume: str | None = None,
    cp: sqlite3.Connection | None = None,
) -> tuple[RunOutcome, FakeClient, FakeClient, list[str]]:
    """Run or resume a lesson with fake clients.

    Args:
        settings: Test settings.
        conn: Database connection.
        words: Word list.
        main_script: Scripted responses of the main client.
        lite_script: Scripted responses of the lite client.
        level: Target level.
        resume: Run id to resume.
        cp: Checkpoint connection. In memory by default.

    Returns:
        The outcome, main client, lite client and progress messages.
    """
    main = FakeClient("gemini", settings.target("main").model, script=main_script)
    lite = FakeClient("gemini", settings.target("lite").model, script=lite_script)
    messages: list[str] = []
    outcome = run_lesson(
        settings,
        conn,
        source="wikinews",
        lesson_date=date(2026, 12, 17),
        target_level=level,
        resume_run_id=resume,
        progress=messages.append,
        clients={"main": main, "lite": lite},
        tracer=Tracer(),
        words=words,
        # LangGraph runs nodes on a worker thread.
        checkpoint_conn=cp or sqlite3.connect(":memory:", check_same_thread=False),
        sleep=lambda s: None,
    )
    return outcome, main, lite, messages


def test_pass_first_time(settings: Settings, conn: sqlite3.Connection, words: WordList) -> None:
    add_article(conn)
    outcome, main, lite, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.status == "ready"
    r = outcome.result
    assert r.drafts_used == 1 and not r.harder_than_requested
    assert r.text == EASY["text"] and r.sentences
    assert r.published_on == date(2012, 10, 21) and "CC BY 4.0" in r.attribution
    assert r.generated_in_dev_mode is False
    assert db.get_catalog_item(conn, "wikinews:1").status == "used"
    assert db.get_run(conn, outcome.run_id)["status"] == "ready"
    calls = [(c["node"], c["model"]) for c in conn.execute("SELECT * FROM llm_calls ORDER BY id")]
    assert calls == [
        ("curator", "gemini-3.5-flash-lite"),
        ("simplifier", "gemini-3.8-flash"),
        ("grammar_check", "gemini-3.5-flash-lite"),
    ]


def test_too_hard_draft_goes_back_with_specific_words(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [HARD, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.status == "ready" and outcome.result.drafts_used == 2
    retry_prompt = main.calls[1][2]
    for word in ("報道", "抗議", "達成"):
        assert word in retry_prompt
    assert f"<previous_draft>\n{HARD['text']}\n</previous_draft>" in retry_prompt
    assert any("draft 1 too hard" in m for m in messages)
    assert any("retrying with" in m and "報道" in m for m in messages)


def test_grammar_problem_goes_back_to_simplifier(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    phrase = EASY_SENTENCE[:6]
    grammar = {
        "offending_grammar": [
            {
                "phrase": phrase,
                "pattern": "〜ざるを得ない",
                "level": "N1",
                "suggestion": "〜しかない",
            }
        ],
        "hard_unlisted_words": [],
        "estimated_level": "N2",
    }
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar, CLEAN_GRAMMAR]},
    )
    assert outcome.result.drafts_used == 2
    assert "〜ざるを得ない" in main.calls[1][2]


def test_still_too_hard_after_three_drafts_publishes_easiest_with_label(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    # Drafts 1 and 3 have three N1 words; draft 2 has one. All are within the length band.
    three_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.68) + HARD_SENTENCE}
    one_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "報道によると電車が来た。"}
    outcome, main, lite, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [three_hard, one_hard, dict(three_hard)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    r = outcome.result
    assert r.harder_than_requested is True
    assert r.drafts_used == 3 and r.chosen_draft == 2
    assert len(main.calls) == 3
    assert [c[0] for c in lite.calls] == ["CuratorChoice"]  # code stage never passed


def test_length_only_failure_is_not_labelled_harder(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.3), "topic_words": []}
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [short, dict(short), dict(short)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    r = outcome.result
    assert r.drafts_used == 3 and r.chosen_draft == 1
    assert r.harder_than_requested is False and r.length_off_target is True


def test_quota_pause_then_resume_without_repeating_finished_calls(
    settings: Settings, conn: sqlite3.Connection, words: WordList, tmp_path: Path
) -> None:
    add_article(conn)
    cp = sqlite3.connect(tmp_path / "cp.sqlite", check_same_thread=False)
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


def test_n1_target_skips_simplifier(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, _ = run(
        settings, conn, words, {}, {"CuratorChoice": [pick_first_candidate]}, level="N1"
    )
    assert outcome.result.drafts_used == 0
    assert outcome.result.text == SOURCE_TEXT
    assert main.calls == []


def test_licence_without_adaptation_is_packaged_unmodified(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(
        conn,
        licence=Licence(
            code="CC-BY-NC-ND-4.0",
            url=None,
            allow_adapt=False,
            allow_share=False,
            share_alike=False,
        ),
    )
    outcome, main, _, _ = run(settings, conn, words, {}, {"CuratorChoice": [pick_first_candidate]})
    assert outcome.result.text == SOURCE_TEXT and main.calls == []


def test_dev_mode_runs_main_role_on_lite_model(
    make_settings: Callable[..., Settings], words: WordList
) -> None:
    settings = make_settings(LLM_MODE="dev")
    conn = db.connect(settings.db_path)
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.result.generated_in_dev_mode is True
    rows = conn.execute("SELECT DISTINCT model, mode FROM llm_calls").fetchall()
    assert [tuple(r) for r in rows] == [("gemini-3.5-flash-lite", "dev")]


def test_multi_part_text_continues_without_curator(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    long_text = "\n\n".join(SOURCE_TEXT for _ in range(8))  # 2,560 characters -> 2 parts
    add_article(conn, text=long_text)
    easy_part = {"text": text_of_ratio(EASY_SENTENCE, "\n\n".join([SOURCE_TEXT] * 4), 0.78)}
    first, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [easy_part]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert (first.result.part, first.result.parts_total) == (1, 2)
    assert db.get_catalog_item(conn, "wikinews:1").status == "in_progress"

    second, _, lite, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [dict(easy_part)]},
        {"GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert second.result.part == 2
    assert "CuratorChoice" not in [c[0] for c in lite.calls]
    assert db.get_catalog_item(conn, "wikinews:1").status == "used"


def test_no_candidates_fails_the_run(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    outcome, _, _, _ = run(settings, conn, words, {}, {})
    assert outcome.status == "failed" and "No unused wikinews items" in outcome.error
    assert db.get_run(conn, outcome.run_id)["status"] == "failed"


def test_failed_run_resumes_from_checkpoint(
    settings: Settings, conn: sqlite3.Connection, words: WordList, tmp_path: Path
) -> None:
    add_article(conn)
    cp = sqlite3.connect(tmp_path / "cp.sqlite", check_same_thread=False)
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


# --- grading decisions --------------------------------------------------------------------------


def grammar_issue(level: str) -> dict:
    """GrammarCheck answer with one issue.

    Args:
        level: Level of the reported pattern.

    Returns:
        The answer as a dict.
    """
    issue = {
        "phrase": EASY_SENTENCE[:6],
        "pattern": "〜ざるを得ない",
        "level": level,
        "suggestion": "〜しかない",
    }
    return {**CLEAN_GRAMMAR, "offending_grammar": [issue]}


def test_grammar_at_the_target_level_does_not_fail_a_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar_issue("N3")]},
    )
    assert outcome.result.drafts_used == 1
    assert outcome.result.harder_than_requested is False


def test_short_article_is_simplified_at_full_length(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    n = char_count(SOURCE_TEXT)
    full = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 1.0)}
    outcome, main, _, _ = run(
        replace(settings, full_length_chars=500),
        conn,
        words,
        {"SimplifiedText": [EASY, full]},  # EASY leaves out a fifth of the text
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert f"Target length: {math.floor(n * 0.9)} to {math.ceil(n * 1.1)} " in main.calls[0][2]
    assert "Too short" in main.calls[1][2]
    assert outcome.result.text == full["text"] and outcome.result.length_off_target is False


def test_draft_with_too_many_unlisted_words_goes_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    unlisted = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。" * 5}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [unlisted, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.result.drafts_used == 2
    assert "words the story is about: サッカー, 野球" in main.calls[1][2]


def test_hard_unlisted_words_warn_but_do_not_fail(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    easy = "電車に乗る人が多い。駅は静か。来年、町で話す。"  # enough words for one to be under 10%
    text = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.65) + easy + "震源の野球。"
    draft = {"text": text, "topic_words": ["震源"]}
    # The topic word and the name were not in the list sent to the model.
    check = {**CLEAN_GRAMMAR, "hard_unlisted_words": ["野球", "震源", "菅義偉官房長官"]}
    outcome, _, lite, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [check]},
    )
    assert outcome.result.drafts_used == 1 and outcome.result.harder_than_requested is False
    assert "<unlisted>\n野球\n</unlisted>" in lite.calls[1][2]
    assert len(lite.calls) == 2  # the extra words did not cost a repair
    assert "  ? Hard words without a JLPT level: 野球" in messages


def test_passed_draft_at_the_rounding_boundary_gets_no_label(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    # Coverage 84.8% and length 90.4%: both pass the grader as whole percentages.
    draft = "町。" * 78 + "住民。" * 14
    add_article(conn, text=draft + "あ" * 21)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [{"text": draft}]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert r.drafts_used == 1 and 0.90 < r.length_ratio < 0.905
    assert r.harder_than_requested is False and r.length_off_target is False


def test_draft_with_unchecked_grammar_does_not_beat_a_checked_one(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.4)}
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, short, dict(short)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar_issue("N2")]},
    )
    r = outcome.result
    assert r.chosen_draft == 1
    assert r.harder_than_requested is True and r.length_off_target is False


def test_fewer_unlisted_words_win_when_every_draft_has_too_many(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    many = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。震源。" * 3}
    fewer = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。" * 4}
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [many, fewer, dict(many)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    assert outcome.result.harder_than_requested is True
    assert outcome.result.chosen_draft == 2


# --- runs and catalog ---------------------------------------------------------------------------


@pytest.fixture
def cp() -> Iterator[sqlite3.Connection]:
    """Checkpoint database shared by the runs of a test.

    Yields:
        The connection.
    """
    c = sqlite3.connect(":memory:", check_same_thread=False)
    yield c
    c.close()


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


def test_finish_part_never_goes_backwards(conn: sqlite3.Connection) -> None:
    add_article(conn)
    for done, expected in ((2, ("in_progress", 2)), (1, ("in_progress", 2)), (3, ("used", 3))):
        db.finish_part(conn, "wikinews:1", parts_done=done, parts_total=3)
        item = db.get_catalog_item(conn, "wikinews:1")
        assert (item.status, item.parts_done) == expected
    db.finish_part(conn, "wikinews:1", parts_done=1, parts_total=3)
    assert db.get_catalog_item(conn, "wikinews:1").status == "used"


def test_crash_before_split_leaves_the_article_unused(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def crash(state: LessonState, deps: Deps) -> dict:
        raise RuntimeError("killed")

    monkeypatch.setattr("digest.graph.build.split", crash)
    add_article(conn)
    with pytest.raises(RuntimeError, match="killed"):
        run(settings, conn, words, {}, {"CuratorChoice": [pick_first_candidate]})
    assert db.get_catalog_item(conn, "wikinews:1").status == "unused"


def test_unsplit_item_does_not_hide_one_with_parts_left(conn: sqlite3.Connection) -> None:
    add_article(conn, article_id="wikinews:1")
    add_article(conn, article_id="wikinews:2")
    db.update_catalog_item(conn, "wikinews:1", status="in_progress")  # left by older versions
    db.update_catalog_item(conn, "wikinews:2", status="in_progress", parts_total=3)
    conn.execute("UPDATE catalog_items SET updated_at = '2026-01-01' WHERE id = 'wikinews:1'")
    assert db.in_progress_item(conn, "wikinews").id == "wikinews:2"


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


def test_resume_in_another_mode_is_refused(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    words: WordList,
    cp: sqlite3.Connection,
) -> None:
    add_article(conn)
    paused = pause_at_simplifier(make_settings(), conn, words, cp)
    with pytest.raises(ResumeError, match="LLM_MODE=normal"):
        run(make_settings(LLM_MODE="dev"), conn, words, {}, {}, resume=paused, cp=cp)
    assert db.get_run(conn, paused)["status"] == "paused_quota"


def test_run_that_died_after_finalize_keeps_its_result(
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
    db.update_run(conn, done.run_id, status="running", result=None)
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
