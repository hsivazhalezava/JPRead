from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from digest.config import Settings
from digest.grading.known import NONE_KNOWN, KnownWords
from digest.grading.wordlist import WordList
from digest.graph.state import LessonState, is_story
from digest.llm.caller import LLMCaller
from digest.prompts import Prompts
from digest.speech.voicevox import SpeechEngine
from digest.tracing import TraceHandle, Tracer

NodeState = Literal["started", "done"]


@dataclass
class Deps:
    """Everything a node needs besides the state. Built once per run."""

    settings: Settings
    conn: sqlite3.Connection
    caller: LLMCaller
    words: WordList
    prompts: Prompts
    tracer: Tracer
    speech: SpeechEngine
    lesson_date: str  # ISO date. A resumed run moves to a new day, unlike its checkpoint
    scp_terms: dict[str, str] = field(default_factory=dict)  # English by Japanese term
    known_grammar: list[str] = field(default_factory=list)  # patterns. Evaluations leave it empty
    known_words: KnownWords = NONE_KNOWN  # evaluations leave it empty too
    # Repairs of steps that failed before a resume. The state does not have them.
    lost_repairs: int = 0
    trace: TraceHandle | None = None
    progress: Callable[[str], None] = field(default=lambda msg: None)
    on_node: Callable[[str, NodeState], None] = field(default=lambda name, state: None)

    def terms(self, state: LessonState) -> dict[str, str]:
        """Terms that the learner is expected to meet in this kind of text.

        Args:
            state: Graph state.

        Returns:
            English by Japanese term. Empty for news.
        """
        return self.scp_terms if is_story(state) else {}

    def repairs_left(self, state: dict) -> int:
        """Output repairs still allowed in this run.

        Args:
            state: Graph state.

        Returns:
            Remaining repairs, not below 0.
        """
        used = self.lost_repairs + state.get("repairs_used", 0)
        return max(0, self.settings.max_repairs_per_run - used)
