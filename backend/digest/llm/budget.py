"""Per-model request budget (SPEC section 7, docs/decisions.md D1, D2).

Every attempted request is a row in llm_calls. Before a request is sent, the row is reserved
inside a BEGIN IMMEDIATE transaction after counting today's rows for that model, so two
processes cannot both take the last request. The day is the Pacific calendar day, matching
Google's reset.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from digest.config import Settings
from digest.llm.errors import DailyLimitReached

PACIFIC = ZoneInfo("America/Los_Angeles")


def budget_day(now: datetime) -> str:
    """The Pacific date a request counts against.

    Args:
        now: Aware datetime.

    Returns:
        ISO date.
    """
    return now.astimezone(PACIFIC).date().isoformat()


def next_reset(now: datetime) -> datetime:
    """The next Pacific midnight.

    Args:
        now: Aware datetime.

    Returns:
        That moment in UTC.
    """
    local = now.astimezone(PACIFIC)
    midnight = datetime(local.year, local.month, local.day, tzinfo=PACIFIC) + timedelta(days=1)
    # Normalise through UTC so a DST change on that day gives the real midnight.
    return midnight.astimezone(UTC)


@dataclass
class Usage:
    model: str
    used: int
    limit: int
    resets_at: datetime

    @property
    def remaining(self) -> int:
        """Requests left today.

        Returns:
            limit - used, not below 0.
        """
        return max(0, self.limit - self.used)


@dataclass
class Reservation:
    call_id: int | None  # None means "wait, then try again"
    wait_seconds: float = 0.0


class Budget:
    def __init__(
        self,
        conn: sqlite3.Connection,
        settings: Settings,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.conn = conn
        self.settings = settings
        self.clock = clock

    def _used(self, model: str, day: str) -> int:
        """Requests recorded for a model on a Pacific day."""
        (used,) = self.conn.execute(
            "SELECT COUNT(*) FROM llm_calls WHERE model = ? AND budget_day = ?", (model, day)
        ).fetchone()
        return used

    def usage(self, model: str) -> Usage:
        """Today's request count for a model.

        Args:
            model: Model id.

        Returns:
            Used, limit and reset time.

        Raises:
            ConfigError: If the model has no configured limit.
        """
        now = self.clock()
        limit = self.settings.limit_for(model)
        used = self._used(model, budget_day(now))
        return Usage(model=model, used=used, limit=limit.rpd, resets_at=next_reset(now))

    def reserve(
        self,
        *,
        model: str,
        provider: str,
        role: str,
        mode: str,
        node: str,
        run_id: str | None,
        purpose: str = "call",
    ) -> Reservation:
        """Reserve one request, or say how long to wait for the per-minute window.

        Args:
            model: Model id.
            provider: Provider name.
            role: Role making the call.
            mode: LLM mode.
            node: Graph node making the call.
            run_id: Run the call belongs to.
            purpose: "call" or "repair".

        Returns:
            A reservation with a call id, or with wait_seconds if the caller has to wait.

        Raises:
            DailyLimitReached: When today's limit for the model is used up.
            ConfigError: If the model has no configured limit.
        """
        limits = self.settings.limit_for(model)  # unknown model -> ConfigError
        now = self.clock()
        day = budget_day(now)
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            used = self._used(model, day)
            if used >= limits.rpd:
                self.conn.execute("ROLLBACK")
                raise DailyLimitReached(model, used, limits.rpd, next_reset(now), "local counter")
            if limits.rpm:
                window_start = (now - timedelta(seconds=60)).isoformat(timespec="seconds")
                recent = self.conn.execute(
                    "SELECT created_at FROM llm_calls WHERE model = ? AND created_at > ? "
                    "ORDER BY created_at",
                    (model, window_start),
                ).fetchall()
                if len(recent) >= limits.rpm:
                    oldest = datetime.fromisoformat(recent[0]["created_at"])
                    wait = (oldest + timedelta(seconds=61) - now).total_seconds()
                    self.conn.execute("ROLLBACK")
                    return Reservation(call_id=None, wait_seconds=max(1.0, wait))
            cur = self.conn.execute(
                """
                INSERT INTO llm_calls (created_at, budget_day, model, provider, role, mode, node,
                                       run_id, purpose)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now.isoformat(timespec="seconds"),
                    day,
                    model,
                    provider,
                    role,
                    mode,
                    node,
                    run_id,
                    purpose,
                ),
            )
            self.conn.execute("COMMIT")
            return Reservation(call_id=cur.lastrowid)
        except DailyLimitReached:
            raise
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise

    def finish(
        self,
        call_id: int,
        *,
        outcome: str,
        error: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        duration_ms: int | None = None,
    ) -> None:
        """Record how a reserved request ended.

        Args:
            call_id: Id from the reservation.
            outcome: Short outcome code.
            error: Error text, truncated to 4000 characters.
            input_tokens: Prompt tokens.
            output_tokens: Response tokens.
            duration_ms: Request duration.
        """
        self.conn.execute(
            """
            UPDATE llm_calls SET outcome = ?, error = ?, input_tokens = ?, output_tokens = ?,
                                 duration_ms = ?
            WHERE id = ?
            """,
            (
                outcome,
                error[:4000] if error else None,
                input_tokens,
                output_tokens,
                duration_ms,
                call_id,
            ),
        )
