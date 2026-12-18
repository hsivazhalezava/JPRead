from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from digest.config import Settings
from digest.grading.wordlist import WordList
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
    trace: TraceHandle | None = None
    progress: Callable[[str], None] = field(default=lambda msg: None)
    on_node: Callable[[str, NodeState], None] = field(default=lambda name, state: None)

    def repairs_left(self, state: dict) -> int:
        """Output repairs still allowed in this run.

        Args:
            state: Graph state.

        Returns:
            Remaining repairs, not below 0.
        """
        return max(0, self.settings.max_repairs_per_run - state.get("repairs_used", 0))
