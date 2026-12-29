"""SQLite storage: the tables, runs and settings. Articles are in db_articles.py, and lessons and
what the learner saves in db_lessons.py. LangGraph checkpoints live in a separate file."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from digest.models import Exclusion

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id            TEXT PRIMARY KEY,
    source        TEXT NOT NULL,
    title         TEXT NOT NULL,
    author        TEXT NOT NULL,
    url           TEXT,
    published_on  TEXT,
    text          TEXT,
    raw_text      TEXT,
    revision_id   TEXT,
    revised_at    TEXT,
    asset_urls    TEXT NOT NULL DEFAULT '{}',
    licence       TEXT NOT NULL,
    content_tags  TEXT NOT NULL DEFAULT '[]',
    imported_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS catalog_items (
    id           TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    article_id   TEXT NOT NULL REFERENCES articles(id),
    title        TEXT NOT NULL,
    opening      TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'unused'
                 CHECK (status IN ('unused', 'in_progress', 'used', 'failed')),
    parts_total  INTEGER,
    parts_done   INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS catalog_source_status ON catalog_items (source, status);

-- The list of free books on tadoku.org, replaced as a whole when it is read again. Books that a
-- lesson has used, or that cannot be used, also have a row in catalog_items.
CREATE TABLE IF NOT EXISTS tadoku_books (
    id         INTEGER PRIMARY KEY,   -- number in the book's address
    title      TEXT NOT NULL,
    level      INTEGER NOT NULL,      -- Tadoku's own level, 0 to 5
    narrated   INTEGER NOT NULL,
    position   INTEGER NOT NULL,      -- order on the page
    listed_at  TEXT NOT NULL
);

-- Every attempted LLM request, including failures and retries (docs/areas/llm.md).
CREATE TABLE IF NOT EXISTS llm_calls (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at     TEXT NOT NULL,      -- UTC ISO timestamp
    budget_day     TEXT NOT NULL,      -- Pacific date the request counts against
    model          TEXT NOT NULL,
    provider       TEXT NOT NULL,
    role           TEXT NOT NULL,      -- short name of the model.
    mode           TEXT NOT NULL,      -- profile.
    node           TEXT NOT NULL,
    run_id         TEXT,
    purpose        TEXT NOT NULL DEFAULT 'call',   -- call | repair
    outcome        TEXT NOT NULL DEFAULT 'pending',
    error          TEXT,
    input_tokens   INTEGER,
    output_tokens  INTEGER,
    duration_ms    INTEGER
);
CREATE INDEX IF NOT EXISTS llm_calls_model_day ON llm_calls (model, budget_day);
CREATE INDEX IF NOT EXISTS llm_calls_model_time ON llm_calls (model, created_at);

-- Cost of each request: the most it can be while it runs, then the real one (llm/budget.py).
CREATE TABLE IF NOT EXISTS llm_costs (
    call_id  INTEGER PRIMARY KEY REFERENCES llm_calls(id),
    usd      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id            TEXT PRIMARY KEY,
    source        TEXT NOT NULL,
    lesson_date   TEXT NOT NULL,
    target_level  TEXT NOT NULL,
    mode          TEXT NOT NULL,
    status        TEXT NOT NULL,
    article_id    TEXT,
    part_index    INTEGER,
    trace_id      TEXT,
    trace_url     TEXT,
    error         TEXT,
    started_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

-- Models a run started with, so that it is not continued with others.
CREATE TABLE IF NOT EXISTS run_models (
    run_id  TEXT PRIMARY KEY REFERENCES runs(id),
    models  TEXT NOT NULL       -- JSON: model id by step
);

CREATE TABLE IF NOT EXISTS lessons (
    id            TEXT PRIMARY KEY,   -- same as the run id
    lesson_date   TEXT NOT NULL,
    source        TEXT NOT NULL,
    article_id    TEXT NOT NULL REFERENCES articles(id),
    part          INTEGER NOT NULL,
    target_level  TEXT NOT NULL,
    data          TEXT NOT NULL,      -- digest.models.Lesson as JSON
    created_at    TEXT NOT NULL
);

-- Runs that make a saved lesson again. lesson_id is the lesson they started from. It is cleared if
-- that lesson is deleted, and the run is still a remake.
CREATE TABLE IF NOT EXISTS remakes (
    run_id     TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    lesson_id  TEXT REFERENCES lessons(id) ON DELETE SET NULL
);

-- A part of a text that ended without a lesson. The part is tried again, up to a limit.
CREATE TABLE IF NOT EXISTS part_failures (
    item_id     TEXT NOT NULL REFERENCES catalog_items(id),
    part_index  INTEGER NOT NULL,
    run_id      TEXT NOT NULL,
    failed_at   TEXT NOT NULL
);

-- A lesson without a row is new.
CREATE TABLE IF NOT EXISTS lesson_progress (
    lesson_id    TEXT PRIMARY KEY REFERENCES lessons(id),
    last_step    TEXT,
    started_at   TEXT NOT NULL,
    finished_at  TEXT
);

-- Development data. It changes neither the lessons nor the level.
CREATE TABLE IF NOT EXISTS lesson_ratings (
    lesson_id  TEXT PRIMARY KEY REFERENCES lessons(id),
    rating     TEXT NOT NULL CHECK (rating IN ('too_easy', 'right', 'too_hard')),
    rated_at   TEXT NOT NULL
);

-- The learner's translations sent to the coach, the last one of each sentence.
CREATE TABLE IF NOT EXISTS coach_feedback (
    lesson_id    TEXT NOT NULL REFERENCES lessons(id),
    sentence     INTEGER NOT NULL,
    translation  TEXT NOT NULL,
    verdict      TEXT NOT NULL CHECK (verdict IN ('right', 'loose', 'too_far', 'wrong')),
    comment      TEXT NOT NULL,
    model        TEXT NOT NULL,
    prompt       TEXT NOT NULL,      -- name@version
    created_at   TEXT NOT NULL,
    PRIMARY KEY (lesson_id, sentence)
);

-- Words and patterns do not belong to a lesson. lesson_id only says where they were first met.
CREATE TABLE IF NOT EXISTS saved_words (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    word            TEXT NOT NULL,      -- dictionary form
    reading         TEXT NOT NULL,
    meaning         TEXT,
    meaning_source  TEXT,
    lesson_id       TEXT REFERENCES lessons(id) ON DELETE SET NULL,
    saved_at        TEXT NOT NULL,
    UNIQUE (word, reading)
);

-- Words the learner knows. Independent of saved_words: a word can be in both.
CREATE TABLE IF NOT EXISTS known_words (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    word            TEXT NOT NULL,      -- dictionary form
    reading         TEXT NOT NULL,
    meaning         TEXT,
    meaning_source  TEXT,
    lesson_id       TEXT REFERENCES lessons(id) ON DELETE SET NULL,
    known_at        TEXT NOT NULL,
    UNIQUE (word, reading)
);

-- Grammar patterns the learner knows, as a note wrote them.
CREATE TABLE IF NOT EXISTS known_grammar (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern    TEXT NOT NULL UNIQUE,
    lesson_id  TEXT REFERENCES lessons(id) ON DELETE SET NULL,
    known_at   TEXT NOT NULL
);

-- Learner settings changed in the app, such as the level. Values are JSON.
CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""


def utcnow() -> str:
    """Current time as stored in the database.

    Returns:
        UTC ISO timestamp to the second.
    """
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    """Open the app database, creating the file and tables if needed.

    Args:
        path: Database file.

    Returns:
        A connection in autocommit mode with rows addressable by name.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    # isolation_level=None: we manage transactions explicitly (BEGIN IMMEDIATE in the budget).
    conn = sqlite3.connect(path, isolation_level=None, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=DELETE")  # WAL loses rows on a Docker Desktop mount (D42)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


# --- runs --------------------------------------------------------------------------------------


def create_run(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    source: str,
    lesson_date: str,
    target_level: str,
    mode: str,
    models: dict[str, str],
    remake_of: str | None = None,
) -> None:
    """Record a new run with status "running".

    Args:
        conn: Database connection.
        run_id: Run id.
        source: Source name.
        lesson_date: ISO date of the lesson.
        target_level: Target JLPT level.
        mode: Profile.
        models: Model id by step.
        remake_of: Id of the lesson this run makes again.
    """
    now = utcnow()
    conn.execute(
        """
        INSERT INTO runs (id, source, lesson_date, target_level, mode, status, started_at,
                          updated_at)
        VALUES (?, ?, ?, ?, ?, 'running', ?, ?)
        """,
        (run_id, source, lesson_date, target_level, mode, now, now),
    )
    conn.execute(
        "INSERT INTO run_models (run_id, models) VALUES (?, ?)", (run_id, json.dumps(models))
    )
    if remake_of:
        conn.execute("INSERT INTO remakes (run_id, lesson_id) VALUES (?, ?)", (run_id, remake_of))


def run_models(conn: sqlite3.Connection, run_id: str) -> dict[str, str] | None:
    """Models a run started with.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        Model id by step, or None if none are stored.
    """
    row = conn.execute("SELECT models FROM run_models WHERE run_id = ?", (run_id,)).fetchone()
    return json.loads(row["models"]) if row else None


def update_run(conn: sqlite3.Connection, run_id: str, **fields: object) -> None:
    """Update fields of a run.

    Args:
        conn: Database connection.
        run_id: Run id.
        **fields: Columns to set.

    Raises:
        ValueError: If a field may not be updated.
    """
    allowed = {
        "status",
        "lesson_date",
        "article_id",
        "part_index",
        "trace_id",
        "trace_url",
        "error",
    }
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"Unknown run fields: {unknown}")
    if not fields:
        return
    assignments = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(
        f"UPDATE runs SET {assignments}, updated_at = ? WHERE id = ?",
        (*fields.values(), utcnow(), run_id),
    )


def get_run(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row | None:
    """Load a run row.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        The row, or None if there is no such run.
    """
    return conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()


def runs_for_date(conn: sqlite3.Connection, lesson_date: str) -> list[sqlite3.Row]:
    """The runs for a lesson date, most recently updated first. That is not the order they were
    started in: resuming a run updates it.

    Args:
        conn: Database connection.
        lesson_date: ISO date.

    Returns:
        The run rows.
    """
    return conn.execute(
        "SELECT * FROM runs WHERE lesson_date = ? ORDER BY updated_at DESC, rowid DESC",
        (lesson_date,),
    ).fetchall()


def unfinished_runs(conn: sqlite3.Connection, *, failed_since: str) -> list[sqlite3.Row]:
    """Runs without a lesson, most recently updated first.

    Args:
        conn: Database connection.
        failed_since: UTC ISO timestamp. Failed runs that ended before it are left out.

    Returns:
        The run rows. One with status "running" may be in progress.
    """
    return conn.execute(
        """
        SELECT * FROM runs
        WHERE status IN ('running', 'paused_quota', 'paused_spending', 'interrupted')
           OR (status = 'failed' AND updated_at >= ?)
        ORDER BY updated_at DESC, rowid DESC
        """,
        (failed_since,),
    ).fetchall()


def runs_of_source(conn: sqlite3.Connection, source: str) -> list[sqlite3.Row]:
    """Every run of a source, whatever its status.

    Args:
        conn: Database connection.
        source: Source name.

    Returns:
        The run rows.
    """
    return conn.execute("SELECT * FROM runs WHERE source = ?", (source,)).fetchall()


def get_remake(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row | None:
    """The remakes row of a run, with the lesson_date of the lesson it was started from.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        The row, or None if the run is not a remake.
    """
    return conn.execute(
        "SELECT remakes.*, lessons.lesson_date FROM remakes "
        "LEFT JOIN lessons ON lessons.id = remakes.lesson_id WHERE run_id = ?",
        (run_id,),
    ).fetchone()


def remake_ids(conn: sqlite3.Connection) -> set[str]:
    """Runs that are remakes.

    Args:
        conn: Database connection.

    Returns:
        The run ids, which are also the ids of the lessons they made.
    """
    return {row["run_id"] for row in conn.execute("SELECT run_id FROM remakes")}


def unfinished_remakes(conn: sqlite3.Connection, lesson_ids: Iterable[str]) -> set[str]:
    """Remakes started from one of these lessons that have not made a lesson.

    Args:
        conn: Database connection.
        lesson_ids: Lesson ids.

    Returns:
        The run ids.
    """
    rows = conn.execute(
        "SELECT run_id FROM remakes WHERE lesson_id IN (SELECT value FROM json_each(?)) "
        "AND run_id NOT IN (SELECT id FROM lessons)",
        (json.dumps(list(lesson_ids)),),
    ).fetchall()
    return {row["run_id"] for row in rows}


def delete_runs(conn: sqlite3.Connection, run_ids: Iterable[str]) -> None:
    """Delete runs. Their LLM requests stay.

    Args:
        conn: Database connection.
        run_ids: Run ids.
    """
    ids = [(run_id,) for run_id in run_ids]
    conn.executemany("DELETE FROM run_models WHERE run_id = ?", ids)
    conn.executemany("DELETE FROM runs WHERE id = ?", ids)


def count_repairs(conn: sqlite3.Connection, run_id: str) -> int:
    """Repairs that a run got an answer to. Retries of one repair count once.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        The number of repairs.
    """
    (count,) = conn.execute(
        "SELECT COUNT(*) FROM llm_calls WHERE run_id = ? AND purpose = 'repair' "
        "AND outcome IN ('ok', 'invalid_output')",
        (run_id,),
    ).fetchone()
    return count


def llm_calls_for_run(conn: sqlite3.Connection, run_id: str) -> list[sqlite3.Row]:
    """Every LLM request a run made, in order.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        The llm_calls rows.
    """
    return conn.execute(
        "SELECT * FROM llm_calls WHERE run_id = ? ORDER BY id", (run_id,)
    ).fetchall()


# --- settings ----------------------------------------------------------------------------------


def get_setting(conn: sqlite3.Connection, key: str) -> object | None:
    """A learner setting.

    Args:
        conn: Database connection.
        key: Setting name.

    Returns:
        The stored value, or None if it was never set.
    """
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else None


def set_setting(conn: sqlite3.Connection, key: str, value: object) -> None:
    """Store a learner setting.

    Args:
        conn: Database connection.
        key: Setting name.
        value: JSON-serialisable value.
    """
    conn.execute(
        """
        INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, json.dumps(value, ensure_ascii=False), utcnow()),
    )


def target_level(conn: sqlite3.Connection, default: str) -> str:
    """The learner's level: the one set in the app, or the configured default.

    Args:
        conn: Database connection.
        default: Level from config.yaml.

    Returns:
        The level.
    """
    level = get_setting(conn, "level")
    return level if isinstance(level, str) else default


def voice_speaker(conn: sqlite3.Connection, default: int) -> int:
    """The VOICEVOX style used for new audio: the one chosen in the app, or the configured one.

    Args:
        conn: Database connection.
        default: speech.speaker from config.yaml.

    Returns:
        The style id.
    """
    speaker = get_setting(conn, "speaker")
    return speaker if isinstance(speaker, int) and not isinstance(speaker, bool) else default


def monthly_limit(conn: sqlite3.Connection, default: float) -> float:
    """What the requests of a month may cost: as set in the app, or as configured.

    Args:
        conn: Database connection.
        default: llm.budget.monthly_eur from config.yaml.

    Returns:
        EUR.
    """
    limit = get_setting(conn, "monthly_eur")
    return float(limit) if isinstance(limit, int | float) else default


def content_exclusions(conn: sqlite3.Connection, default: Iterable[Exclusion]) -> list[Exclusion]:
    """Topics to leave out of lessons: as chosen in the app, or as configured.

    Args:
        conn: Database connection.
        default: content.exclude from config.yaml.

    Returns:
        The kinds of content.
    """
    chosen = get_setting(conn, "exclude")
    return chosen if isinstance(chosen, list) else list(default)
