"""SQLite storage. One file for app data; LangGraph checkpoints live in a separate file."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from digest.models import (
    Article,
    CatalogItem,
    Exclusion,
    ItemStatus,
    KnownGrammar,
    Lesson,
    LessonStep,
    Licence,
    ListedBook,
    Progress,
    Rating,
    SavedWord,
    SentenceFeedback,
    Source,
)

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
    result        TEXT,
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

CREATE TABLE IF NOT EXISTS saved_words (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    word            TEXT NOT NULL,      -- dictionary form
    reading         TEXT NOT NULL,
    meaning         TEXT,
    meaning_source  TEXT,
    lesson_id       TEXT NOT NULL REFERENCES lessons(id),
    saved_at        TEXT NOT NULL,
    UNIQUE (word, reading)
);

-- Grammar patterns the learner knows, as a note wrote them.
CREATE TABLE IF NOT EXISTS known_grammar (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern    TEXT NOT NULL UNIQUE,
    lesson_id  TEXT NOT NULL REFERENCES lessons(id),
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


# --- articles and catalog -------------------------------------------------------------------


def article_version(
    conn: sqlite3.Connection, article_id: str
) -> tuple[str | None, str | None] | None:
    """Stored source revision and cleaned text of an article.

    Args:
        conn: Database connection.
        article_id: Article id.

    Returns:
        (revision id, text), or None if the article is not stored.
    """
    row = conn.execute(
        "SELECT revision_id, text FROM articles WHERE id = ?", (article_id,)
    ).fetchone()
    return (row["revision_id"], row["text"]) if row else None


def upsert_article(
    conn: sqlite3.Connection,
    article: Article,
    *,
    raw_text: str | None,
    revision_id: str | None,
    revised_at: str | None,
) -> None:
    """Insert an article or overwrite the stored one. content_tags are kept on update.

    Args:
        conn: Database connection.
        article: Article to store.
        raw_text: Text as it came from the source.
        revision_id: Source revision.
        revised_at: When the source revision was made.
    """
    conn.execute(
        """
        INSERT INTO articles (id, source, title, author, url, published_on, text, raw_text,
                              revision_id, revised_at, asset_urls, licence, content_tags,
                              imported_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (id) DO UPDATE SET
            title = excluded.title, author = excluded.author, url = excluded.url,
            published_on = excluded.published_on, text = excluded.text,
            raw_text = excluded.raw_text, revision_id = excluded.revision_id,
            revised_at = excluded.revised_at, asset_urls = excluded.asset_urls,
            licence = excluded.licence, imported_at = excluded.imported_at
        """,
        (
            article.id,
            article.source,
            article.title,
            article.author,
            article.url,
            article.published_on.isoformat() if article.published_on else None,
            article.text,
            raw_text,
            revision_id,
            revised_at,
            json.dumps(article.asset_urls),
            article.licence.model_dump_json(),
            json.dumps(article.content_tags, ensure_ascii=False),
            utcnow(),
        ),
    )


def get_article(conn: sqlite3.Connection, article_id: str) -> Article | None:
    """Load an article.

    Args:
        conn: Database connection.
        article_id: Article id.

    Returns:
        The article, or None if there is no such id.
    """
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if row is None:
        return None
    return Article(
        id=row["id"],
        source=row["source"],
        title=row["title"],
        author=row["author"],
        url=row["url"],
        published_on=row["published_on"],
        text=row["text"],
        asset_urls=json.loads(row["asset_urls"]),
        licence=Licence.model_validate_json(row["licence"]),
        content_tags=json.loads(row["content_tags"]),
    )


def set_content_tags(conn: sqlite3.Connection, article_id: str, tags: list[str]) -> None:
    """Replace an article's content tags.

    Args:
        conn: Database connection.
        article_id: Article id.
        tags: New tags.
    """
    conn.execute(
        "UPDATE articles SET content_tags = ? WHERE id = ?",
        (json.dumps(tags, ensure_ascii=False), article_id),
    )


def ensure_catalog_item(conn: sqlite3.Connection, item: CatalogItem) -> bool:
    """Insert if new, otherwise refresh title and opening. Never resets status.

    Args:
        conn: Database connection.
        item: Item to store.

    Returns:
        True if inserted.
    """
    exists = conn.execute("SELECT 1 FROM catalog_items WHERE id = ?", (item.id,)).fetchone()
    if exists:
        conn.execute(
            "UPDATE catalog_items SET title = ?, opening = ? WHERE id = ?",
            (item.title, item.opening, item.id),
        )
        return False
    conn.execute(
        """
        INSERT INTO catalog_items (id, source, article_id, title, opening, status, updated_at)
        VALUES (?, ?, ?, ?, ?, 'unused', ?)
        """,
        (item.id, item.source, item.article_id, item.title, item.opening, utcnow()),
    )
    return True


def _catalog_item(row: sqlite3.Row) -> CatalogItem:
    return CatalogItem(
        id=row["id"],
        source=row["source"],
        article_id=row["article_id"],
        title=row["title"],
        opening=row["opening"],
        status=row["status"],
        parts_total=row["parts_total"],
        parts_done=row["parts_done"],
    )


def get_catalog_item(conn: sqlite3.Connection, item_id: str) -> CatalogItem | None:
    """Load a catalog item.

    Args:
        conn: Database connection.
        item_id: Item id.

    Returns:
        The item, or None if there is no such id.
    """
    row = conn.execute("SELECT * FROM catalog_items WHERE id = ?", (item_id,)).fetchone()
    return _catalog_item(row) if row else None


def in_progress_item(conn: sqlite3.Connection, source: str) -> CatalogItem | None:
    """Least recently updated in-progress item of a source that has been split into parts.

    Args:
        conn: Database connection.
        source: Source name.

    Returns:
        The item, or None if nothing is in progress.
    """
    row = conn.execute(
        "SELECT * FROM catalog_items WHERE source = ? AND status = 'in_progress' "
        "AND parts_total IS NOT NULL ORDER BY updated_at LIMIT 1",
        (source,),
    ).fetchone()
    return _catalog_item(row) if row else None


# Catalog items that are unused and whose article has none of the given content tags.
_UNUSED_WITHOUT_TAGS = """
    SELECT c.* FROM catalog_items c JOIN articles a ON a.id = c.article_id
    WHERE c.source = ? AND c.status = 'unused' AND NOT EXISTS (
        SELECT 1 FROM json_each(a.content_tags) tag
        WHERE tag.value IN (SELECT value FROM json_each(?))
    )
"""


def sample_unused(
    conn: sqlite3.Connection, source: str, limit: int, seed: str, without_tags: Iterable[str]
) -> list[CatalogItem]:
    """Deterministic sample per seed (the run id), so a resumed run sees the same candidates.

    Args:
        conn: Database connection.
        source: Source name.
        limit: Maximum number of items.
        seed: Sampling seed.
        without_tags: Articles with one of these content tags are left out.

    Returns:
        Up to limit unused items.
    """
    rows = conn.execute(_UNUSED_WITHOUT_TAGS, (source, json.dumps(list(without_tags)))).fetchall()
    return _sample(rows, limit, seed)


def _sample(rows: list[sqlite3.Row], limit: int, seed: str) -> list[CatalogItem]:
    rows = sorted(rows, key=lambda r: hashlib.sha256(f"{seed}:{r['id']}".encode()).hexdigest())
    return [_catalog_item(r) for r in rows[:limit]]


def sample_shortest_unused(
    conn: sqlite3.Connection,
    source: str,
    limit: int,
    seed: str,
    without_tags: Iterable[str],
    *,
    pool: int,
) -> list[CatalogItem]:
    """Like sample_unused, but only from the shortest unused items.

    Args:
        conn: Database connection.
        source: Source name.
        limit: Maximum number of items.
        seed: Sampling seed.
        without_tags: Articles with one of these content tags are left out.
        pool: How many of the shortest items to sample from.

    Returns:
        Up to limit unused items.
    """
    rows = conn.execute(
        f"{_UNUSED_WITHOUT_TAGS} ORDER BY LENGTH(a.text), c.id LIMIT ?",
        (source, json.dumps(list(without_tags)), pool),
    ).fetchall()
    return _sample(rows, limit, seed)


def newest_unused(
    conn: sqlite3.Connection, source: str, without_tags: Iterable[str]
) -> CatalogItem | None:
    """The unused item of a source that was added last.

    Args:
        conn: Database connection.
        source: Source name.
        without_tags: Articles with one of these content tags are left out.

    Returns:
        The item, or None if there is none.
    """
    row = conn.execute(
        f"{_UNUSED_WITHOUT_TAGS} ORDER BY c.rowid DESC LIMIT 1",
        (source, json.dumps(list(without_tags))),
    ).fetchone()
    return _catalog_item(row) if row else None


def next_pasted(conn: sqlite3.Connection, without_tags: Iterable[str]) -> CatalogItem | None:
    """The pasted text the next lesson uses: the one pasted last, then one in progress.

    Args:
        conn: Database connection.
        without_tags: Articles with one of these content tags are left out.

    Returns:
        The item, or None if no pasted text is waiting.
    """
    return newest_unused(conn, Source.PASTE, without_tags) or in_progress_item(conn, Source.PASTE)


def update_catalog_item(
    conn: sqlite3.Connection,
    item_id: str,
    *,
    status: ItemStatus,
    parts_total: int | None = None,
) -> None:
    """Set an item's status and, when given, its part count.

    Args:
        conn: Database connection.
        item_id: Item id.
        status: New status.
        parts_total: Number of parts. None keeps the stored value.
    """
    conn.execute(
        """
        UPDATE catalog_items
        SET status = ?, parts_total = COALESCE(?, parts_total), updated_at = ?
        WHERE id = ?
        """,
        (status, parts_total, utcnow(), item_id),
    )


def finish_part(
    conn: sqlite3.Connection, item_id: str, *, parts_done: int, parts_total: int
) -> None:
    """Record a finished part. Never lowers parts_done or reopens a used item, because a
    resumed run can be older than what the catalog already holds.

    Args:
        conn: Database connection.
        item_id: Item id.
        parts_done: Finished parts, including this one.
        parts_total: Number of parts.
    """
    conn.execute(
        """
        UPDATE catalog_items
        SET status = CASE WHEN status = 'used' OR MAX(parts_done, :done) >= :total
                          THEN 'used' ELSE 'in_progress' END,
            parts_done = MAX(parts_done, :done), updated_at = :now
        WHERE id = :id
        """,
        {"done": parts_done, "total": parts_total, "now": utcnow(), "id": item_id},
    )


def fail_part(
    conn: sqlite3.Connection, item_id: str, part_index: int, *, run_id: str, max_failures: int
) -> bool:
    """Record that no lesson could be made from a part.

    A text with several parts stays in progress, so the next run tries the part again, until
    it has failed max_failures times. A text with one part is given up at once.

    Args:
        conn: Database connection.
        item_id: Item id.
        part_index: The part, from 0.
        run_id: The run that failed.
        max_failures: Failures of a part after which the text is given up.

    Returns:
        True if the text was given up, so that new runs skip it.
    """
    conn.execute(
        "INSERT INTO part_failures (item_id, part_index, run_id, failed_at) VALUES (?, ?, ?, ?)",
        (item_id, part_index, run_id, utcnow()),
    )
    (failures,) = conn.execute(
        "SELECT COUNT(*) FROM part_failures WHERE item_id = ? AND part_index = ?",
        (item_id, part_index),
    ).fetchone()
    item = get_catalog_item(conn, item_id)
    if item is not None and (item.parts_total or 1) > 1 and failures < max_failures:
        return False
    update_catalog_item(conn, item_id, status=ItemStatus.FAILED)
    return True


def replace_tadoku_books(
    conn: sqlite3.Connection, books: list[ListedBook], *, listed_at: str
) -> None:
    """Replace the stored list of Tadoku books.

    Args:
        conn: Database connection.
        books: The books, in the order of the page.
        listed_at: UTC ISO timestamp of the list.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("DELETE FROM tadoku_books")
        conn.executemany(
            "INSERT OR IGNORE INTO tadoku_books (id, title, level, narrated, position, listed_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (b.id, b.title, b.level, b.narrated, position, listed_at)
                for position, b in enumerate(books)
            ],
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def tadoku_list_time(conn: sqlite3.Connection) -> str | None:
    """When the stored list of Tadoku books was read.

    Args:
        conn: Database connection.

    Returns:
        UTC ISO timestamp, or None if there is no list yet.
    """
    return conn.execute("SELECT MAX(listed_at) FROM tadoku_books").fetchone()[0]


def unread_tadoku_books(conn: sqlite3.Connection, start_level: int) -> list[ListedBook]:
    """Books with narration that no lesson has used, easiest first.

    Args:
        conn: Database connection.
        start_level: Lowest level to include.

    Returns:
        The books.
    """
    rows = conn.execute(
        """
        SELECT b.id, b.title, b.level, b.narrated FROM tadoku_books b
        LEFT JOIN catalog_items c ON c.id = ? || b.id
        WHERE b.narrated AND b.level >= ? AND COALESCE(c.status, 'unused') = 'unused'
        ORDER BY b.level, b.position
        """,
        (f"{Source.TADOKU}:", start_level),
    ).fetchall()
    return [ListedBook.model_validate(dict(row)) for row in rows]


def catalog_counts(conn: sqlite3.Connection, source: str) -> dict[str, int]:
    """Number of catalog items per status.

    Args:
        conn: Database connection.
        source: Source name.

    Returns:
        Counts keyed by status. Statuses with no items are absent.
    """
    rows = conn.execute(
        "SELECT status, COUNT(*) AS n FROM catalog_items WHERE source = ? GROUP BY status",
        (source,),
    ).fetchall()
    return {r["status"]: r["n"] for r in rows}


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
    """Update fields of a run. result is stored as JSON.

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
        "result",
        "trace_id",
        "trace_url",
        "error",
    }
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"Unknown run fields: {unknown}")
    if not fields:
        return
    values = [json.dumps(v, ensure_ascii=False) if k == "result" else v for k, v in fields.items()]
    assignments = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(
        f"UPDATE runs SET {assignments}, updated_at = ? WHERE id = ?",
        (*values, utcnow(), run_id),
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


# --- lessons -----------------------------------------------------------------------------------


def save_lesson(conn: sqlite3.Connection, lesson: Lesson) -> None:
    """Insert a lesson or replace its stored content.

    Args:
        conn: Database connection.
        lesson: Lesson to store.

    Raises:
        LookupError: If the lesson's article is not in the database. Nothing is stored then.
    """
    cursor = conn.execute(
        """
        INSERT INTO lessons (id, lesson_date, source, article_id, part, target_level, data,
                             created_at)
        SELECT ?, ?, source, id, ?, ?, ?, ? FROM articles WHERE id = ?
        ON CONFLICT (id) DO UPDATE SET
            data = excluded.data, lesson_date = excluded.lesson_date
        """,
        (
            lesson.id,
            lesson.lesson_date.isoformat(),
            lesson.part,
            lesson.target_level or "",  # the column is NOT NULL; a book has no target
            lesson.model_dump_json(),
            utcnow(),
            lesson.article_id,
        ),
    )
    # The source column comes from the article row, so without it nothing is inserted.
    if cursor.rowcount == 0:
        raise LookupError(f"Lesson {lesson.id}: article {lesson.article_id} is not stored.")


def get_lesson(conn: sqlite3.Connection, lesson_id: str) -> Lesson | None:
    """Load a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id, which is the id of its run.

    Returns:
        The lesson, or None if there is no such id.
    """
    row = conn.execute("SELECT data FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    return Lesson.model_validate_json(row["data"]) if row else None


def list_lessons(
    conn: sqlite3.Connection, *, source: str | None = None, level: str | None = None
) -> list[tuple[str, Lesson]]:
    """Saved lessons, newest first.

    Args:
        conn: Database connection.
        source: Only lessons from this source.
        level: Only lessons with this target level.

    Returns:
        (source, lesson) pairs.
    """
    rows = conn.execute(
        """
        SELECT source, data FROM lessons
        WHERE (:source IS NULL OR source = :source) AND (:level IS NULL OR target_level = :level)
        ORDER BY lesson_date DESC, created_at DESC
        """,
        {"source": source, "level": level},
    ).fetchall()
    return [(r["source"], Lesson.model_validate_json(r["data"])) for r in rows]


def lesson_source(conn: sqlite3.Connection, lesson_id: str) -> str | None:
    """Source of a saved lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The source name, or None if there is no such lesson.
    """
    row = conn.execute("SELECT source FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    return row["source"] if row else None


def save_progress(
    conn: sqlite3.Connection, lesson_id: str, *, step: LessonStep | None, finished: bool
) -> None:
    """Record that the learner worked on a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        step: The step that is open. None keeps the stored one.
        finished: Whether the lesson is done. False never takes that back.
    """
    now = utcnow()
    conn.execute(
        """
        INSERT INTO lesson_progress (lesson_id, last_step, started_at, finished_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (lesson_id) DO UPDATE SET
            last_step = COALESCE(excluded.last_step, last_step),
            finished_at = COALESCE(finished_at, excluded.finished_at)
        """,
        (lesson_id, step, now, now if finished else None),
    )


def lessons_progress(conn: sqlite3.Connection, lesson_id: str | None = None) -> dict[str, Progress]:
    """Progress of the lessons that were started.

    Args:
        conn: Database connection.
        lesson_id: Only this lesson.

    Returns:
        Progress by lesson id. New lessons are absent.
    """
    rows = conn.execute(
        "SELECT * FROM lesson_progress WHERE :id IS NULL OR lesson_id = :id", {"id": lesson_id}
    ).fetchall()
    return {
        r["lesson_id"]: Progress(
            status="done" if r["finished_at"] else "started", last_step=r["last_step"]
        )
        for r in rows
    }


def save_rating(conn: sqlite3.Connection, lesson_id: str, rating: Rating) -> None:
    """Store the learner's rating of a lesson, replacing an earlier one.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        rating: The rating.
    """
    conn.execute(
        """
        INSERT INTO lesson_ratings (lesson_id, rating, rated_at) VALUES (?, ?, ?)
        ON CONFLICT (lesson_id) DO UPDATE SET
            rating = excluded.rating, rated_at = excluded.rated_at
        """,
        (lesson_id, rating, utcnow()),
    )


def lesson_rating(conn: sqlite3.Connection, lesson_id: str) -> Rating | None:
    """The learner's rating of a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The rating, or None if the lesson was not rated.
    """
    row = conn.execute(
        "SELECT rating FROM lesson_ratings WHERE lesson_id = ?", (lesson_id,)
    ).fetchone()
    return row["rating"] if row else None


def save_feedback(
    conn: sqlite3.Connection,
    lesson_id: str,
    feedback: list[SentenceFeedback],
    *,
    model: str,
    prompt: str,
) -> None:
    """Store the coach's feedback, replacing earlier feedback on the same sentences.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        feedback: Feedback per sentence.
        model: Model that gave it.
        prompt: Name and version of the prompt.
    """
    now = utcnow()
    conn.executemany(
        """
        INSERT OR REPLACE INTO coach_feedback
            (lesson_id, sentence, translation, verdict, comment, model, prompt, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (lesson_id, f.sentence, f.translation, f.verdict, f.comment, model, prompt, now)
            for f in feedback
        ],
    )


def lesson_feedback(conn: sqlite3.Connection, lesson_id: str) -> list[SentenceFeedback]:
    """The stored feedback on a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The last feedback on each sentence that has one, by sentence number.
    """
    rows = conn.execute(
        "SELECT sentence, translation, verdict, comment FROM coach_feedback "
        "WHERE lesson_id = ? ORDER BY sentence",
        (lesson_id,),
    ).fetchall()
    return [SentenceFeedback.model_validate(dict(r)) for r in rows]


def latest_lesson_for_date(conn: sqlite3.Connection, lesson_date: str) -> Lesson | None:
    """The most recently created lesson for a date.

    Args:
        conn: Database connection.
        lesson_date: ISO date.

    Returns:
        The lesson, or None if there is none for that date.
    """
    row = conn.execute(
        "SELECT data FROM lessons WHERE lesson_date = ? ORDER BY created_at DESC LIMIT 1",
        (lesson_date,),
    ).fetchone()
    return Lesson.model_validate_json(row["data"]) if row else None


def latest_run_for_date(conn: sqlite3.Connection, lesson_date: str) -> sqlite3.Row | None:
    """The run for a lesson date that changed last. A resumed run can be older than others.

    Args:
        conn: Database connection.
        lesson_date: ISO date.

    Returns:
        The run row, or None if no run has that date.
    """
    return conn.execute(
        "SELECT * FROM runs WHERE lesson_date = ? ORDER BY updated_at DESC, rowid DESC LIMIT 1",
        (lesson_date,),
    ).fetchone()


def unfinished_runs(conn: sqlite3.Connection, *, failed_since: str) -> list[sqlite3.Row]:
    """Runs without a lesson, the one that changed last first.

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


# --- saved words -------------------------------------------------------------------------------

_SAVED_WORDS = """
    SELECT w.*, json_extract(l.data, '$.title') AS lesson_title
    FROM saved_words w JOIN lessons l ON l.id = w.lesson_id
"""


def save_word(
    conn: sqlite3.Connection,
    *,
    word: str,
    reading: str,
    meaning: str | None,
    meaning_source: str | None,
    lesson_id: str,
) -> SavedWord:
    """Add a word to the learner's list. A word that is in it already is left as it is.

    Args:
        conn: Database connection.
        word: Dictionary form.
        reading: Its reading.
        meaning: English meaning.
        meaning_source: Where the meaning came from.
        lesson_id: The lesson it is saved from.

    Returns:
        The stored word.
    """
    conn.execute(
        """
        INSERT INTO saved_words (word, reading, meaning, meaning_source, lesson_id, saved_at)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (word, reading) DO NOTHING
        """,
        (word, reading, meaning, meaning_source, lesson_id, utcnow()),
    )
    row = conn.execute(
        f"{_SAVED_WORDS} WHERE w.word = ? AND w.reading = ?", (word, reading)
    ).fetchone()
    return SavedWord.model_validate(dict(row))


def saved_words(conn: sqlite3.Connection) -> list[SavedWord]:
    """The learner's words, the newest first.

    Args:
        conn: Database connection.

    Returns:
        The words.
    """
    rows = conn.execute(f"{_SAVED_WORDS} ORDER BY w.id DESC").fetchall()
    return [SavedWord.model_validate(dict(r)) for r in rows]


def delete_word(conn: sqlite3.Connection, word_id: int) -> bool:
    """Remove a word from the learner's list.

    Args:
        conn: Database connection.
        word_id: Id of the saved word.

    Returns:
        False if there is no such word.
    """
    return conn.execute("DELETE FROM saved_words WHERE id = ?", (word_id,)).rowcount > 0


# --- known grammar -----------------------------------------------------------------------------

_KNOWN_GRAMMAR = """
    SELECT g.*, json_extract(l.data, '$.title') AS lesson_title
    FROM known_grammar g JOIN lessons l ON l.id = g.lesson_id
"""


def add_known_grammar(conn: sqlite3.Connection, pattern: str, lesson_id: str) -> KnownGrammar:
    """Add a pattern the learner knows. One that is in the list already is left as it is.

    Args:
        conn: Database connection.
        pattern: Grammar pattern, as the note has it.
        lesson_id: The lesson of the note.

    Returns:
        The stored pattern.
    """
    conn.execute(
        """
        INSERT INTO known_grammar (pattern, lesson_id, known_at)
        VALUES (?, ?, ?) ON CONFLICT (pattern) DO NOTHING
        """,
        (pattern, lesson_id, utcnow()),
    )
    row = conn.execute(f"{_KNOWN_GRAMMAR} WHERE g.pattern = ?", (pattern,)).fetchone()
    return KnownGrammar.model_validate(dict(row))


def known_grammar(conn: sqlite3.Connection) -> list[KnownGrammar]:
    """The patterns the learner knows, the newest first.

    Args:
        conn: Database connection.

    Returns:
        The patterns.
    """
    rows = conn.execute(f"{_KNOWN_GRAMMAR} ORDER BY g.id DESC").fetchall()
    return [KnownGrammar.model_validate(dict(r)) for r in rows]


def delete_known_grammar(conn: sqlite3.Connection, grammar_id: int) -> bool:
    """Remove a pattern from the ones the learner knows.

    Args:
        conn: Database connection.
        grammar_id: Id of the pattern.

    Returns:
        False if there is no such pattern.
    """
    return conn.execute("DELETE FROM known_grammar WHERE id = ?", (grammar_id,)).rowcount > 0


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
