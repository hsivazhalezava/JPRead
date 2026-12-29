"""Runs a lesson with the fake LLM, and answers for it, for the graph and runner tests."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date

from digest import db_lessons
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.models import KnownGrammar, KnownWord
from digest.runner import RunOutcome, run_lesson
from digest.tracing import Tracer
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    FAITHFUL,
    HARD_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    FakeSpeech,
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
    source: str = "wikinews",
    resume: str | None = None,
    remake: str | None = None,
    day: date = date(2026, 12, 17),
    cp: sqlite3.Connection | None = None,
    speech: FakeSpeech | None = None,
    tracer: Tracer | None = None,
) -> tuple[RunOutcome, FakeClient, FakeClient, list[str]]:
    """Run or resume a lesson with fake clients.

    Unless scripted, the content check finds nothing, every fidelity check passes and the
    translator answers for every sentence.

    Args:
        settings: Test settings.
        conn: Database connection.
        words: Word list.
        main_script: Scripted responses of the main client.
        lite_script: Scripted responses of the lite client.
        level: Target level.
        source: Source of a new run.
        resume: Run id to resume.
        remake: Id of a lesson to make again.
        day: Lesson date.
        cp: Checkpoint connection. In memory by default.
        speech: Speech engine. Down by default.
        tracer: Tracer. A no-op one by default.

    Returns:
        The outcome, main client, lite client and progress messages.
    """
    # The budget waits for the per-minute window on the real clock, so it is off here.
    # test_budget and test_caller cover it.
    settings = replace(
        settings, limits={m: replace(lim, rpm=None) for m, lim in settings.limits.items()}
    )
    main = FakeClient(
        "gemini",
        settings.models["main"].model,
        script=main_script,
        defaults={"FidelityCheck": FAITHFUL, "Translation": translate_all},
    )
    lite = FakeClient(
        "gemini",
        settings.models["lite"].model,
        script=lite_script,
        defaults={"ContentCheck": {"found": []}},
    )
    messages: list[str] = []
    # LangGraph runs nodes on a worker thread.
    own_cp = cp is None
    cp = cp or sqlite3.connect(":memory:", check_same_thread=False)
    try:
        outcome = run_lesson(
            settings,
            conn,
            source=source,
            lesson_date=day,
            target_level=level,
            resume_run_id=resume,
            remake_lesson_id=remake,
            progress=messages.append,
            clients={"main": main, "lite": lite},
            tracer=tracer or Tracer(),
            words=words,
            speech=speech or FakeSpeech(settings.audio_dir, up=False),
            checkpoint_conn=cp,
            sleep=lambda s: None,
        )
    finally:
        if own_cp:
            cp.close()
    return outcome, main, lite, messages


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


def unfaithful(n: int) -> list[dict]:
    """Fidelity answers that each report an added fact.

    Args:
        n: Number of answers.

    Returns:
        The answers.
    """
    issue = {"kind": "added", "source_quote": "", "draft_quote": "電車", "explanation": "Added."}
    return [{"issues": [issue]} for _ in range(n)]


def know(conn: sqlite3.Connection, *patterns: str, words: tuple[tuple[str, str], ...] = ()) -> None:
    """Mark patterns and words as known, from a lesson that is stored for it.

    Args:
        conn: Database connection.
        *patterns: The patterns.
        words: Spelling and reading of each word.
    """
    conn.execute(
        "INSERT INTO lessons (id, lesson_date, source, article_id, part, target_level, data, "
        "created_at) SELECT 'old', '2026-12-01', source, id, 1, 'N3', '{\"title\": \"Old\"}', '' "
        "FROM articles LIMIT 1"
    )
    for pattern in patterns:
        db_lessons.add_entry(conn, KnownGrammar, pattern=pattern, lesson_id="old")
    for word, reading in words:
        db_lessons.add_entry(conn, KnownWord, word=word, reading=reading, lesson_id="old")


def grammar_issues(*issues: tuple[str, str]) -> dict:
    """GrammarCheck answer with several patterns.

    Args:
        *issues: Pattern and level of each.

    Returns:
        The answer as a dict.
    """
    found = [
        {"phrase": EASY_SENTENCE[:6], "pattern": p, "level": level, "suggestion": "〜"}
        for p, level in issues
    ]
    return {**CLEAN_GRAMMAR, "offending_grammar": found}


TWO_PATTERNS = [("〜に加え", "N2"), ("〜に加え / 〜に加えて", "N2"), ("〜ものの", "N2")]
