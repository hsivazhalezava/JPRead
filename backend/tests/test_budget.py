from __future__ import annotations

import multiprocessing
import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from digest import db
from digest.config import ModelLimits, Settings
from digest.llm.budget import Budget, Reservation, budget_day, next_month, next_reset
from digest.llm.errors import DailyLimitReached, SpendingLimitReached


def reserve(
    budget: Budget, model: str = "gemini-4-hydrogen", role: str = "main", max_usd: float = 0.0
) -> Reservation:
    """Reserve one request with fixed test values.

    Args:
        budget: Budget.
        model: Model id.
        role: Short name of the model.
        max_usd: The most it can cost.

    Returns:
        The reservation.
    """
    return budget.reserve(
        model=model,
        provider="gemini",
        role=role,
        mode="main",
        node="test",
        run_id="r1",
        max_usd=max_usd,
    )


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def test_stops_at_configured_limit(
    make_settings: Callable[..., Settings], open_db: Callable[[Settings], sqlite3.Connection]
) -> None:
    settings = make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 3}')
    conn = open_db(settings)
    clock = Clock(datetime(2026, 12, 17, 20, 0, tzinfo=UTC))
    budget = Budget(conn, settings, clock)
    for minute in range(3):
        clock.now = clock.now.replace(minute=minute * 2)  # stay under 5/min
        assert reserve(budget).call_id is not None
    with pytest.raises(DailyLimitReached) as e:
        reserve(budget)
    assert e.value.used == 3 and e.value.limit == 3
    assert budget.usage("gemini-4-hydrogen").remaining == 0


def test_limits_are_per_model(
    make_settings: Callable[..., Settings], open_db: Callable[[Settings], sqlite3.Connection]
) -> None:
    settings = make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 1}')
    conn = open_db(settings)
    budget = Budget(conn, settings, Clock(datetime(2026, 12, 17, 20, 0, tzinfo=UTC)))
    reserve(budget)
    with pytest.raises(DailyLimitReached):
        reserve(budget)
    # The lite model has its own counter.
    assert reserve(budget, model="gemini-3.5-flash-lite", role="lite").call_id is not None


def test_failed_calls_count(
    make_settings: Callable[..., Settings], open_db: Callable[[Settings], sqlite3.Connection]
) -> None:
    settings = make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 1}')
    conn = open_db(settings)
    budget = Budget(conn, settings, Clock(datetime(2026, 12, 17, 20, 0, tzinfo=UTC)))
    r = reserve(budget)
    budget.finish(r.call_id, outcome="transient_error", error="503")
    with pytest.raises(DailyLimitReached):
        reserve(budget)


def test_day_resets_at_midnight_pacific() -> None:
    # 17 Dec 2026 is winter time: Pacific midnight is 08:00 UTC.
    before = datetime(2026, 12, 18, 7, 59, tzinfo=UTC)
    after = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
    assert budget_day(before) == "2026-12-17"
    assert budget_day(after) == "2026-12-18"
    assert next_reset(before) == after
    # Summer time: Pacific midnight is 07:00 UTC.
    assert next_reset(datetime(2026, 7, 1, 12, 0, tzinfo=UTC)) == datetime(
        2026, 7, 2, 7, 0, tzinfo=UTC
    )


def test_counter_resets_on_new_pacific_day(
    make_settings: Callable[..., Settings], open_db: Callable[[Settings], sqlite3.Connection]
) -> None:
    settings = make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 1}')
    conn = open_db(settings)
    clock = Clock(datetime(2026, 12, 18, 7, 59, tzinfo=UTC))
    budget = Budget(conn, settings, clock)
    reserve(budget)
    with pytest.raises(DailyLimitReached):
        reserve(budget)
    clock.now = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
    assert reserve(budget).call_id is not None


def test_per_minute_limit_asks_to_wait_until_the_oldest_request_is_a_minute_old(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    start = datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
    clock = Clock(start)
    budget = Budget(conn, settings, clock)
    for i in range(5):  # the limit of the main model
        clock.now = start + timedelta(seconds=i)
        assert reserve(budget).call_id is not None

    clock.now = start + timedelta(seconds=10)
    refused = reserve(budget)
    assert refused.call_id is None and refused.wait_seconds == 51
    assert budget.usage("gemini-4-hydrogen").used == 5  # a refused request is not counted
    # The lite model has its own window.
    assert reserve(budget, model="gemini-3.5-flash-lite", role="lite").call_id is not None

    clock.now += timedelta(seconds=refused.wait_seconds)
    assert reserve(budget).call_id is not None


# --- spending: the test config has 5 EUR a month and 1.25 USD per EUR, so 6.25 USD ---------------


def test_a_request_that_could_go_over_the_monthly_limit_is_refused(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    clock = Clock(datetime(2026, 12, 17, 20, 0, tzinfo=UTC))
    budget = Budget(conn, settings, clock)
    reserve(budget, max_usd=5.0)
    with pytest.raises(SpendingLimitReached, match=r"4\.00 of 5\.00 EUR .* up to 1\.60 EUR") as e:
        reserve(budget, max_usd=2.0)
    assert e.value.resets_at == datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    assert budget.usage("gemini-4-hydrogen").used == 1  # a refused request is not counted
    # The limit is for all models together.
    with pytest.raises(SpendingLimitReached):
        reserve(budget, model="gemini-3.5-flash-lite", role="lite", max_usd=2.0)
    assert reserve(budget, max_usd=1.25).call_id is not None  # exactly up to the limit


def test_the_real_cost_replaces_the_reservation(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    budget = Budget(conn, settings)
    known, unknown = reserve(budget, max_usd=2.5), reserve(budget, max_usd=2.5)
    assert budget.spending().spent == pytest.approx(4.0)
    budget.finish(known.call_id, outcome="ok", usd=0.25)
    budget.finish(unknown.call_id, outcome="transient_error")
    assert budget.spending().spent == pytest.approx(2.2)


def test_the_limit_set_in_the_app_counts_at_once(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    budget = Budget(conn, settings)
    db.set_setting(conn, "monthly_eur", 0)
    with pytest.raises(SpendingLimitReached):
        reserve(budget, max_usd=0.01)
    db.set_setting(conn, "monthly_eur", 20)
    assert reserve(budget, max_usd=20.0).call_id is not None
    assert budget.spending().limit == 20


def test_spending_starts_again_with_the_pacific_month(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    clock = Clock(datetime(2027, 1, 1, 7, 59, tzinfo=UTC))  # 31 December in California
    budget = Budget(conn, settings, clock)
    reserve(budget, max_usd=6.0)
    assert next_month(clock.now) == datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    clock.now = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    assert budget.spending().spent == 0
    assert next_month(clock.now) == datetime(2027, 2, 1, 8, 0, tzinfo=UTC)


def test_unknown_model_is_refused(settings: Settings, conn: sqlite3.Connection) -> None:
    from digest.config import ConfigError

    budget = Budget(conn, settings)
    with pytest.raises(ConfigError):
        reserve(budget, model="gemini-unknown")


def test_two_processes_cannot_exceed_limit(make_settings: Callable[..., Settings]) -> None:
    """Separate connections reserving at once never take more than the limit."""
    settings = make_settings(MAX_DAILY_REQUESTS='{"gemini-3.5-flash-lite": 10}')
    db.connect(settings.db_path).close()
    granted: list[int | None] = []
    errors: list[Exception] = []
    start = threading.Barrier(4)

    def worker() -> None:
        conn = db.connect(settings.db_path)
        budget = Budget(conn, settings)
        start.wait()
        try:
            for _ in range(10):
                r = reserve(budget, model="gemini-3.5-flash-lite", role="lite")
                granted.append(r.call_id)
        except DailyLimitReached:
            pass
        except Exception as e:  # would otherwise only end this thread
            errors.append(e)
        finally:
            conn.close()

    # rpm 15 > limit 10, so the per-minute window does not interfere.
    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(granted) == 10 and None not in granted


def test_a_free_request_goes_through_over_the_limit(
    settings: Settings, conn: sqlite3.Connection
) -> None:
    budget = Budget(conn, settings)
    reserve(budget, max_usd=5.0)
    db.set_setting(conn, "monthly_eur", 0)
    assert reserve(budget, max_usd=0.0).call_id is not None


def reserve_many(settings: Settings, count: int) -> list[int | None]:
    """Reserve requests over a connection of its own, as another process of the app does.

    Args:
        settings: Settings.
        count: Number of requests.

    Returns:
        The call ids.
    """
    with closing(db.connect(settings.db_path)) as conn:
        budget = Budget(conn, settings)
        return [reserve(budget, "no-minute-limit").call_id for _ in range(count)]


def test_parallel_processes_get_their_own_rows(settings: Settings) -> None:
    settings = replace(settings, limits={"no-minute-limit": ModelLimits(rpd=1000)})
    db.connect(settings.db_path).close()

    with multiprocessing.Pool(6) as pool:
        ids = sum(pool.starmap(reserve_many, [(settings, 20)] * 6, chunksize=1), [])

    with closing(db.connect(settings.db_path)) as conn:
        rows = [row["id"] for row in conn.execute("SELECT id FROM llm_calls ORDER BY id")]
    assert sorted(ids) == rows == list(range(1, 121))
