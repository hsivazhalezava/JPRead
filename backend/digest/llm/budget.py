"""Requests per model and day, and money per month (docs/areas/llm.md, D2, D41).

Every attempted request is a row in llm_calls. Before a request is sent, the row is reserved
inside a BEGIN IMMEDIATE transaction after counting today's rows for that model, so two
processes cannot both take the last request. The day is the Pacific calendar day, matching
Google's reset.

The same transaction reserves the most that the request can cost, as a row in llm_costs. The real
cost replaces it when the request ends. If nobody knows it, after a timeout or a crash, the
reservation stays.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from digest import db
from digest.config import Settings
from digest.llm.errors import DailyLimitReached, SpendingLimitReached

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


def next_month(now: datetime) -> datetime:
    """The start of the next Pacific month, when the spending limit resets.

    Args:
        now: Aware datetime.

    Returns:
        That moment in UTC.
    """
    local = now.astimezone(PACIFIC)
    year, month = (local.year + 1, 1) if local.month == 12 else (local.year, local.month + 1)
    return datetime(year, month, 1, tzinfo=PACIFIC).astimezone(UTC)


@dataclass
class Spending:
    """Cost of all requests this month, with what is reserved for those in progress."""

    spent: float  # EUR
    limit: float  # EUR
    resets_at: datetime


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

    def spending(self) -> Spending:
        """This month's cost against the limit, which can be changed in the app at any time.

        Returns:
            Spent, limit and reset time.
        """
        now = self.clock()
        (usd,) = self.conn.execute(
            """
            SELECT COALESCE(SUM(k.usd), 0) FROM llm_costs k JOIN llm_calls c ON c.id = k.call_id
            WHERE substr(c.budget_day, 1, 7) = ?
            """,
            (budget_day(now)[:7],),
        ).fetchone()
        return Spending(
            spent=usd / self.settings.usd_per_eur,
            limit=db.monthly_limit(self.conn, self.settings.monthly_eur),
            resets_at=next_month(now),
        )

    def reserve(
        self,
        *,
        model: str,
        provider: str,
        role: str,
        mode: str,
        node: str,
        run_id: str | None,
        max_usd: float,
        purpose: str = "call",
    ) -> Reservation:
        """Reserve one request, or say how long to wait for the per-minute window.

        Args:
            model: Model id.
            provider: Provider name.
            role: Short name of the model.
            mode: Profile.
            node: Graph node making the call.
            run_id: Run the call belongs to.
            max_usd: The most the request can cost.
            purpose: "call" or "repair".

        Returns:
            A reservation with a call id, or with wait_seconds if the caller has to wait.

        Raises:
            DailyLimitReached: When today's limit for the model is used up.
            SpendingLimitReached: When the request could go over the monthly limit.
            ConfigError: If the model has no configured limit.
        """
        limits = self.settings.limit_for(model)  # unknown model -> ConfigError
        now = self.clock()
        day = budget_day(now)
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            used = self._used(model, day)
            if used >= limits.rpd:
                raise DailyLimitReached(model, used, limits.rpd, next_reset(now), "local counter")
            s = self.spending()
            max_eur = max_usd / self.settings.usd_per_eur
            # A free request goes through even if the month is already over the limit.
            if max_usd and s.spent + max_eur > s.limit:
                raise SpendingLimitReached(model, s.spent, s.limit, max_eur, s.resets_at)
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
            self.conn.execute(
                "INSERT INTO llm_costs (call_id, usd) VALUES (?, ?)", (cur.lastrowid, max_usd)
            )
            self.conn.execute("COMMIT")
            return Reservation(call_id=cur.lastrowid)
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
        usd: float | None = None,
    ) -> None:
        """Record how a reserved request ended.

        Args:
            call_id: Id from the reservation.
            outcome: Short outcome code.
            error: Error text, truncated to 4000 characters.
            input_tokens: Prompt tokens.
            output_tokens: Response tokens.
            duration_ms: Request duration.
            usd: What it cost. None if unknown, which keeps the reservation.
        """
        if usd is not None:
            self.conn.execute("UPDATE llm_costs SET usd = ? WHERE call_id = ?", (usd, call_id))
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
