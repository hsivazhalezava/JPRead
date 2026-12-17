"""One place where LLM requests are made: budget, retries, repair and tracing (SPEC section 7)."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

import pydantic

from digest.config import Role, Settings
from digest.llm.budget import Budget
from digest.llm.errors import (
    DailyLimitReached,
    Fatal,
    InvalidOutput,
    RateLimited,
    Transient,
)
from digest.llm.factory import LLMClient, LLMResult
from digest.tracing import Tracer

T = TypeVar("T", bound=pydantic.BaseModel)
Validator = Callable[[pydantic.BaseModel], list[str]]

MAX_RATE_RETRIES = 3
DEFAULT_MINUTE_WAIT = 30.0
# Gemini answers 503 "high demand" in bursts that last tens of seconds.
# Two retries only: each one counts against the daily cap.
TRANSIENT_WAITS = (45.0, 90.0)


@dataclass
class CallResult[M: pydantic.BaseModel]:
    output: M
    repairs_used: int


def _usage_details(input_tokens: int | None, output_tokens: int | None) -> dict[str, int]:
    counts = {"input": input_tokens, "output": output_tokens}
    return {k: v for k, v in counts.items() if v is not None}


class LLMCaller:
    def __init__(
        self,
        settings: Settings,
        budget: Budget,
        clients: dict[Role, LLMClient],
        tracer: Tracer,
        sleep: Callable[[float], None] = time.sleep,
        on_wait: Callable[[str], None] | None = None,
    ) -> None:
        self.settings = settings
        self.budget = budget
        self.clients = clients
        self.tracer = tracer
        self.sleep = sleep
        self.on_wait = on_wait or (lambda msg: None)

    def call(
        self,
        *,
        role: Role,
        node: str,
        run_id: str | None,
        system: str,
        user: str,
        schema: type[T],
        repairs_left: int,
        validator: Validator | None = None,
    ) -> CallResult[T]:
        """Make one logical call. Invalid output gets one repair attempt if any are left.

        Args:
            role: "main" or "lite".
            node: Graph node making the call.
            run_id: Run the call belongs to.
            system: System prompt.
            user: User prompt.
            schema: Model the output must match.
            repairs_left: Repairs still allowed in this run.
            validator: Extra checks; returns a list of errors.

        Returns:
            The parsed output and number of repairs used.

        Raises:
            InvalidOutput: If the output is unusable and cannot be repaired.
            DailyLimitReached: If the quota is used up or a 429 persists.
            Transient: If retries are exhausted.
            Fatal: If retrying would not help.
        """
        try:
            result = self._attempt(role, node, run_id, system, user, schema, "call", validator)
            return CallResult(result.parsed, 0)  # type: ignore[arg-type]
        except InvalidOutput as first:
            if repairs_left <= 0:
                raise
            repair_user = (
                f"{user}\n\n"
                "Your previous answer could not be used:\n"
                f"{first}\n\n"
                "Previous answer:\n"
                f"{first.raw[:6000]}\n\n"
                "Answer again, following the JSON schema and the rules above exactly."
            )
            result = self._attempt(
                role, node, run_id, system, repair_user, schema, "repair", validator
            )
            return CallResult(result.parsed, 1)  # type: ignore[arg-type]

    def _reserve(self, role: Role, node: str, run_id: str | None, purpose: str) -> int:
        """Reserve a request, waiting for the per-minute window if needed. Returns the call id."""
        target = self.settings.target(role)
        while True:
            reservation = self.budget.reserve(
                model=target.model,
                provider=target.provider,
                role=role,
                mode=self.settings.mode,
                node=node,
                run_id=run_id,
                purpose=purpose,
            )
            if reservation.call_id is not None:
                return reservation.call_id
            self.on_wait(
                f"{target.model}: per-minute limit reached locally, "
                f"waiting {reservation.wait_seconds:.0f}s"
            )
            self.sleep(reservation.wait_seconds)

    def _attempt(
        self,
        role: Role,
        node: str,
        run_id: str | None,
        system: str,
        user: str,
        schema: type[pydantic.BaseModel],
        purpose: str,
        validator: Validator | None,
    ) -> LLMResult:
        client = self.clients[role]
        target = self.settings.target(role)
        max_tokens = self.settings.max_output_tokens[
            "lite" if self.settings.mode == "dev" else role
        ]

        rate_retries = transient_retries = 0
        while True:
            call_id = self._reserve(role, node, run_id, purpose)
            started = time.monotonic()

            with self.tracer.generation(
                name=f"{node}.{purpose}",
                model=target.model,
                input={"system": system, "user": user},
                metadata={
                    "role": role,
                    "provider": target.provider,
                    "attempt": rate_retries + transient_retries + 1,
                },
            ) as gen:
                try:
                    result = client.generate(
                        system=system, user=user, schema=schema, max_output_tokens=max_tokens
                    )
                    errors = validator(result.parsed) if validator else []
                    if errors:
                        raise InvalidOutput(
                            "; ".join(errors),
                            result.raw,
                            result.input_tokens,
                            result.output_tokens,
                        )
                except RateLimited as e:
                    self._finish(call_id, started, f"rate_limited_{e.kind}", e.detail)
                    gen.update(level="WARNING", status_message=str(e))
                    usage = self.budget.usage(target.model)
                    if e.kind == "day":
                        raise DailyLimitReached(
                            target.model,
                            usage.used,
                            usage.limit,
                            usage.resets_at,
                            "provider reported the daily quota as exhausted",
                        ) from None
                    if rate_retries == MAX_RATE_RETRIES:
                        # D8: a 429 that still fails after 3 retries pauses the run.
                        raise DailyLimitReached(
                            target.model,
                            usage.used,
                            usage.limit,
                            usage.resets_at,
                            f"provider still rate limited after {MAX_RATE_RETRIES} retries",
                        ) from None
                    wait = e.retry_after or DEFAULT_MINUTE_WAIT
                    message = f"rate limited ({e.kind}), waiting {wait:.0f}s"
                    rate_retries += 1
                except Transient as e:
                    self._finish(call_id, started, "transient_error", str(e))
                    gen.update(level="WARNING", status_message=str(e))
                    if transient_retries == len(TRANSIENT_WAITS):
                        raise
                    wait = TRANSIENT_WAITS[transient_retries]
                    message = f"{e}; retrying in {wait:.0f}s"
                    transient_retries += 1
                except InvalidOutput as e:
                    self._finish(
                        call_id,
                        started,
                        "invalid_output",
                        f"{e}\n---\n{e.raw[:2000]}",
                        e.input_tokens,
                        e.output_tokens,
                    )
                    gen.update(
                        output=e.raw,
                        level="WARNING",
                        status_message=str(e)[:500],
                        usage_details=_usage_details(e.input_tokens, e.output_tokens),
                    )
                    raise
                except Fatal as e:
                    self._finish(call_id, started, "fatal_error", str(e))
                    gen.update(level="ERROR", status_message=str(e)[:500])
                    raise
                else:
                    self._finish(
                        call_id, started, "ok", None, result.input_tokens, result.output_tokens
                    )
                    gen.update(
                        output=result.raw,
                        model=target.model,
                        usage_details=_usage_details(result.input_tokens, result.output_tokens),
                    )
                    return result

            # Outside the generation, so the wait is not traced as model time.
            self.on_wait(f"{target.model}: {message}")
            self.sleep(wait)

    def _finish(
        self,
        call_id: int,
        started: float,
        outcome: str,
        error: str | None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> None:
        self.budget.finish(
            call_id,
            outcome=outcome,
            error=error,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            duration_ms=int((time.monotonic() - started) * 1000),
        )
