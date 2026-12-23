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

    def __init__(self, message: str, *, answered: bool = True) -> None:
        """Create the error.

        Args:
            message: What happened.
            answered: Whether the provider answered with an error, which it does not bill. If not,
                as after a timeout, the request may still cost money.
        """
        super().__init__(message)
        self.answered = answered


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


class LimitReached(LLMError):
    """No request is sent before resets_at. A run pauses."""

    def __init__(self, message: str, resets_at: datetime) -> None:
        super().__init__(f"{message} Resets at {resets_at.isoformat(timespec='minutes')}.")
        self.resets_at = resets_at


class DailyLimitReached(LimitReached):
    """Our own counter, or the provider, says today's requests for a model are used up."""

    def __init__(self, model: str, used: int, limit: int, resets_at: datetime, source: str) -> None:
        super().__init__(
            f"Daily request limit reached for {model} ({used}/{limit}, {source}).", resets_at
        )
        self.model = model
        self.used = used
        self.limit = limit
        self.source = source


class SpendingLimitReached(LimitReached):
    """The next request could cost more than is left of the monthly limit."""

    def __init__(
        self, model: str, spent: float, limit: float, request: float, resets_at: datetime
    ) -> None:
        super().__init__(
            f"Monthly spending limit reached: {spent:.2f} of {limit:.2f} EUR used, and the next "
            f"request to {model} could cost up to {request:.2f} EUR.",
            resets_at,
        )
