"""What the routes share: settings, background jobs and factories for real dependencies."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from digest.api.jobs import RunManager, Scheduler, Setup
from digest.config import ModelSpec, Settings
from digest.llm.factory import LLMClient
from digest.speech.voicevox import SpeechEngine, Voice
from digest.tracing import Tracer


class AppSpeech(SpeechEngine, Protocol):
    def voices(self) -> list[Voice]:
        """Every style the engine offers.

        Returns:
            The voices.

        Raises:
            SpeechUnavailable: If the engine does not answer.
        """
        ...

    def close(self) -> None:
        """Release the HTTP connections."""
        ...


@dataclass
class AppContext:
    settings: Settings
    manager: RunManager
    setup: Setup
    scheduler: Scheduler
    today: Callable[[], date]
    speech: Callable[[int], AppSpeech]  # VOICEVOX style id -> engine; closed after use
    client: Callable[[ModelSpec], LLMClient]  # for the coach; closed after use. Runs make their own
    tracer: Tracer
