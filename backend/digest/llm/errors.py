"""Provider-neutral LLM errors. Providers map their own exceptions onto these."""

from __future__ import annotations

from datetime import datetime
from typing import Literal


class LLMError(Exception):
    pass


LimitWindow = Literal["minute", "day", "unknown"]  # which quota a 429 is about


class RateLimited(LLMError):
    """HTTP 429 from the provider."""

    def __init__(
        self,
        kind: LimitWindow,
        retry_after: float | None,
        detail: str,
    ) -> None:
        super().__init__(f"rate limited ({kind}): {detail[:300]}")
        self.kind = kind
        self.retry_after = retry_after
        self.detail = detail


class Transient(LLMError):
    """5xx, timeout or connection error. Worth retrying."""


class Fatal(LLMError):
    """Bad request, authentication, unknown model, refusal. Retrying will not help."""


class Blocked(Fatal):
    """The guardrail against prompt injection stopped the call (llm/guard.py)."""


class InvalidOutput(LLMError):
    """The model answered, but the output did not parse or failed validation."""

    def __init__(
        self,
        message: str,
        raw: str,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> None:
        super().__init__(message)
        self.raw = raw
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class DailyLimitReached(LLMError):
    """Our own counter, or the provider, says today's requests for a model are used up."""

    def __init__(self, model: str, used: int, limit: int, resets_at: datetime, source: str) -> None:
        super().__init__(
            f"Daily request limit reached for {model} ({used}/{limit}, {source}). "
            f"Resets at {resets_at.isoformat(timespec='minutes')}."
        )
        self.model = model
        self.used = used
        self.limit = limit
        self.resets_at = resets_at
        self.source = source
