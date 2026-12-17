"""Graph tests with a fake LLM for every M1 branch (SPEC section 14). No network."""

from __future__ import annotations

import gzip
import math
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from digest import db
from digest.config import Settings
from digest.grading.common import common_words_path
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
    FAITHFUL,
    HARD_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    text_of_ratio,
    translate_all,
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
    speech: FakeSpeech | None = None,
) -> tuple[RunOutcome, FakeClient, FakeClient, list[str]]:
    """Run or resume a lesson with fake clients.

    Unless scripted, every fidelity check passes and the translator answers for every sentence.

    Args:
        settings: Test settings.
        conn: Database connection.
        words: Word list.
        main_script: Scripted responses of the main client.
        lite_script: Scripted responses of the lite client.
        level: Target level.
        resume: Run id to resume.
        cp: Checkpoint connection. In memory by default.
        speech: Speech engine. Down by default.

    Returns:
        The outcome, main client, lite client and progress messages.
    """
    # The budget waits for the per-minute window on the real clock; test_budget covers it.
    settings = replace(
        settings, limits={m: replace(lim, rpm=None) for m, lim in settings.limits.items()}
    )
    main = FakeClient(
        "gemini",
        settings.target("main").model,
        script=main_script,
        defaults={"FidelityCheck": FAITHFUL, "Translation": translate_all},
    )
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
        speech=speech or FakeSpeech(settings.audio_dir, up=False),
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
        ("fidelity_check", "gemini-3.8-flash"),
        ("translator", "gemini-3.8-flash"),
    ]
    assert db.get_lesson(conn, outcome.run_id) == r
    assert [s.en for s in r.sentences] == [f"Sentence {i}." for i in range(1, len(r.sentences) + 1)]
    assert ("会社", "かいしゃ") in [
        (s.text, s.reading) for t in r.sentences[0].tokens for s in t.ruby
    ]
    assert r.voice_credit is None and all(s.audio_path is None for s in r.sentences)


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
    assert [c[0] for c in main.calls] == [
        "SimplifiedText",
        "SimplifiedText",
        "SimplifiedText",
        "FidelityCheck",
        "Translation",
    ]
    assert [c[0] for c in lite.calls] == ["CuratorChoice"]  # code stage never passed


def test_wrong_length_alone_does_not_cost_a_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.3), "topic_words": []}
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [short]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert r.drafts_used == 1 and r.chosen_draft == 1
    assert r.harder_than_requested is False and r.length_off_target is True
    assert any(m.startswith("  ? Too short") for m in messages)


def test_length_note_goes_along_when_a_draft_is_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short_and_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.3) + HARD_SENTENCE}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [short_and_hard, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    retry = main.calls[1][2]
    assert "報道" in retry and "If you can without making the text harder: Too short" in retry
    assert outcome.result.drafts_used == 2 and outcome.result.length_off_target is False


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
    assert [c[0] for c in main.calls] == ["Translation"]
    assert outcome.result.sentences[0].en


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
    assert outcome.result.sentences[0].en is None and not outcome.result.glossary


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
    outcome, main, _, _ = run(
        replace(settings, full_length_chars=500),
        conn,
        words,
        {"SimplifiedText": [EASY]},  # EASY leaves out a fifth of the text
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert f"Target length: {math.floor(n * 0.9)} to {math.ceil(n * 1.1)} " in main.calls[0][2]
    assert outcome.result.drafts_used == 1 and outcome.result.length_off_target is True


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
    add_article(conn, text=SOURCE_TEXT + "震源は不明。")  # the topic word is from the source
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
    # Drafts 2 and 3 have fewer level problems on paper, but their grammar was never checked.
    hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "報道によると電車が来た。"}
    outcome, _, _, _ = run(
        replace(settings, hard_words=0),
        conn,
        words,
        {"SimplifiedText": [EASY, hard, dict(hard)]},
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


def test_lesson_of_an_unknown_article_is_not_saved(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    orphan = outcome.result.model_copy(update={"id": "other", "article_id": "wikinews:404"})
    with pytest.raises(LookupError, match="wikinews:404 is not stored"):
        db.save_lesson(conn, orphan)
    assert db.get_lesson(conn, "other") is None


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


# --- fidelity, translation, speech (M2) ---------------------------------------------------------

# The source says 二十三日 (the 23rd).
WRONG_NUMBER = {
    "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7)
    + "駅は静か。町の人が多い。電車は25日に走る。"
}
RIGHT_NUMBER = {
    "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7)
    + "駅は静か。町の人が多い。電車は23日に走る。"
}


def test_planted_wrong_number_is_caught_and_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [WRONG_NUMBER, RIGHT_NUMBER]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    assert "guardrail: draft 1 failed" in messages
    # The guardrail fails draft 1 in code, so the fidelity model only sees draft 2.
    assert [c[0] for c in main.calls] == [
        "SimplifiedText",
        "SimplifiedText",
        "FidelityCheck",
        "Translation",
    ]
    assert "The number 25 is not in the source" in main.calls[1][2]
    assert "電車は23日に走る" in main.calls[2][2]
    assert outcome.status == "ready" and outcome.result.chosen_draft == 2


def test_the_model_cannot_overrule_the_guardrail(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    wrong = [WRONG_NUMBER, dict(WRONG_NUMBER), dict(WRONG_NUMBER)]
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        # Every draft is easy enough, and the model would call each one faithful.
        {"SimplifiedText": wrong, "FidelityCheck": [FAITHFUL] * 3},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 3},
    )
    assert outcome.status == "failed" and "is faithful to the source" in outcome.error
    assert "FidelityCheck" not in [c[0] for c in main.calls]
    assert db.get_catalog_item(conn, "wikinews:1").status == "failed"


def test_added_name_is_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    draft = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "大阪の駅は静か。"}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    assert "The name 大阪 is not in the source" in main.calls[1][2]
    assert outcome.result.chosen_draft == 2


def test_proportion_written_another_way_is_not_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    # From a real run: the source said 全体の1%, the draft 全体の百分の一.
    add_article(conn, text=SOURCE_TEXT + "電車の1%を使う。")
    draft = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "電車の百分の一を使う。"}
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert "guardrail: draft 1 passed" in messages
    assert outcome.result.chosen_draft == 1


def test_fidelity_issue_goes_back_with_both_quotes(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    issue = {
        "kind": "claim",
        "source_quote": "試験走行を報道陣に公開した",
        "draft_quote": "新しい電車を作りました",
        "explanation": "The company showed a test run; it did not build the train that day.",
    }
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, EASY], "FidelityCheck": [{"issues": [issue]}, FAITHFUL]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    retry = main.calls[2][2]
    assert '"新しい電車を作りました" (source: "試験走行を報道陣に公開した")' in retry
    assert "it did not build the train" in retry
    assert outcome.result.drafts_used == 2


def unfaithful(n: int) -> list[dict]:
    """Fidelity answers that each report an added fact.

    Args:
        n: Number of answers.

    Returns:
        The answers.
    """
    issue = {"kind": "added", "source_quote": "", "draft_quote": "電車", "explanation": "Added."}
    return [{"issues": [issue], "numbers": []} for _ in range(n)]


def test_no_faithful_draft_fails_the_run_and_skips_the_article(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, dict(EASY), dict(EASY)], "FidelityCheck": unfaithful(3)},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 3},
        cp=cp,
    )
    assert outcome.status == "failed" and not outcome.resumable
    assert "is faithful to the source" in outcome.error
    assert "Translation" not in [c[0] for c in main.calls]
    assert db.get_catalog_item(conn, "wikinews:1").status == "failed"
    assert db.get_lesson(conn, outcome.run_id) is None
    with pytest.raises(ResumeError, match="is faithful to the source"):
        run(settings, conn, words, {}, {}, resume=outcome.run_id, cp=cp)


def test_after_the_last_draft_the_easiest_unchecked_drafts_are_checked(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    three_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.68) + HARD_SENTENCE}
    one_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "報道によると電車が来た。"}
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {
            "SimplifiedText": [three_hard, one_hard, dict(three_hard)],
            # Draft 2 is the easiest and fails; draft 1 is next and passes.
            "FidelityCheck": [*unfaithful(1), FAITHFUL],
        },
        {"CuratorChoice": [pick_first_candidate]},
    )
    assert "fidelity: draft 2 failed" in messages and "fidelity: draft 1 passed" in messages
    assert outcome.result.chosen_draft == 1 and outcome.result.harder_than_requested
    assert [c[0] for c in main.calls].count("FidelityCheck") == 2


def test_a_draft_that_failed_fidelity_is_not_checked_again(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    # Draft 1 passes the grader and fails fidelity; drafts 2 and 3 are too hard.
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, HARD, dict(HARD)], "FidelityCheck": unfaithful(3)},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    checked = [m for m in messages if m.startswith("fidelity: draft")]
    assert checked == [
        "fidelity: draft 1 failed",
        "fidelity: draft 2 failed",
        "fidelity: draft 3 failed",
    ]
    assert outcome.status == "failed"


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
        down.speak = interrupt  # type: ignore[method-assign]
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


def test_speech_adds_audio_credit_and_reading_marker(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    speech = FakeSpeech(settings.audio_dir, reading="ゼンゼンチガウヨミ")
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
        speech=speech,
    )
    r = outcome.result
    assert r.voice_credit == "VOICEVOX:ずんだもん"
    assert all(s.audio_path and s.audio_path.startswith("audio/") for s in r.sentences)
    assert all(s.check_reading for s in r.sentences)
    assert any("check reading of sentence 1" in m for m in messages)


def test_lesson_is_saved_without_audio_when_voicevox_is_down(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert outcome.status == "ready" and r.voice_credit is None
    assert not any(s.audio_path for s in r.sentences)
    assert any("connection refused" in m for m in messages)

    from digest.graph.nodes.speech import add_audio

    sentences, credit = add_audio(
        r.sentences, FakeSpeech(settings.audio_dir), settings.data_dir, messages.append
    )
    assert credit == "VOICEVOX:ずんだもん" and all(s.audio_path for s in sentences)


def test_glossary_takes_meanings_in_context_and_lists_hard_words(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    text = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.72) + "住民が集まる。"
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [{"text": text}]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert "<words>\n住民\n</words>" in main.calls[-1][2]
    (item,) = outcome.result.glossary
    assert (item.word, item.reading, item.level) == ("住民", "じゅうみん", "N2")
    assert (item.meaning, item.meaning_source) == ("meaning of 住民", "llm")
    assert outcome.result.dictionary_credit is None
    assert outcome.result.grammar_notes[0].pattern == "が"


def translate_without_glossary(system: str, user: str, schema: type) -> dict:
    """Scripted translator answer that gives no glossary meanings.

    Args:
        system: System prompt.
        user: User prompt.
        schema: Expected output model.

    Returns:
        A Translation as a dict.
    """
    return {**translate_all(system, user, schema), "glossary": []}


# 容疑者 is missing, but its parts are there. 住民 is missing altogether.
PARTS_JMDICT = """<JMdict>
<entry><k_ele><keb>容疑</keb></k_ele><r_ele><reb>ようぎ</reb></r_ele>
<sense><gloss>suspicion</gloss></sense><sense><gloss>charge</gloss></sense></entry>
<entry><k_ele><keb>者</keb></k_ele><r_ele><reb>もの</reb></r_ele>
<sense><gloss>person (humble)</gloss></sense></entry>
<entry><k_ele><keb>者</keb></k_ele><r_ele><reb>しゃ</reb></r_ele>
<sense><gloss>person</gloss><gloss>-er</gloss></sense></entry>
</JMdict>""".encode()


def test_glossary_word_without_a_meaning_is_kept_and_compounds_use_their_parts(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    path = common_words_path(settings.downloads_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(PARTS_JMDICT))
    add_article(conn, text=SOURCE_TEXT + "容疑者は逮捕された。")
    draft = {
        "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.72) + "容疑者と住民。",
        "topic_words": ["容疑者"],
    }
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft], "Translation": [translate_without_glossary]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    glossary = {g.word: (g.meaning, g.meaning_source) for g in outcome.result.glossary}
    assert glossary == {
        "容疑者": ("容疑 (suspicion) + 者 (person, -er)", "jmdict_parts"),
        "住民": (None, None),
    }
    assert outcome.result.dictionary_credit is not None
    assert "annotate: no meaning found for 住民, kept with its reading only" in messages
