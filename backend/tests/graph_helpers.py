"""Runs a lesson with the fake LLM, for the graph and runner tests."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date

from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.runner import RunOutcome, run_lesson
from digest.tracing import Tracer
from tests.conftest import (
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
        settings.target("main").model,
        script=main_script,
        defaults={"FidelityCheck": FAITHFUL, "Translation": translate_all},
    )
    lite = FakeClient(
        "gemini",
        settings.target("lite").model,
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
            lesson_date=date(2026, 12, 17),
            target_level=level,
            resume_run_id=resume,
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
