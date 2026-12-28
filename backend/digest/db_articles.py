"""Articles, the catalog of which are unused, in progress or done, and the list of Tadoku books."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable

from digest.db import utcnow
from digest.models import Article, CatalogItem, ItemStatus, Licence, ListedBook, Source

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


def get_article(conn: sqlite3.Connection, article_id: str) -> Article:
    """Load an article.

    Args:
        conn: Database connection.
        article_id: Id of a stored article.

    Returns:
        The article.

    Raises:
        LookupError: If there is no such id.
    """
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if row is None:
        raise LookupError(f"Article {article_id} is not stored.")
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


def offer_again(conn: sqlite3.Connection, article_id: str) -> None:
    """Make a text unused, as if no lesson had been tried from it.

    Args:
        conn: Database connection.
        article_id: Article id.
    """
    _forget_failures(conn, article_id)
    # Without a part count, the topics left out are checked again.
    conn.execute(
        "UPDATE catalog_items SET status = 'unused', parts_total = NULL, parts_done = 0, "
        "updated_at = ? WHERE article_id = ?",
        (utcnow(), article_id),
    )


def never_offer_again(conn: sqlite3.Connection, article_id: str) -> None:
    """Mark a text as used, also if it has parts without a lesson.

    Args:
        conn: Database connection.
        article_id: Article id.
    """
    _forget_failures(conn, article_id)
    conn.execute(
        "UPDATE catalog_items SET status = 'used', updated_at = ? WHERE article_id = ?",
        (utcnow(), article_id),
    )


def erase_article(conn: sqlite3.Connection, article_id: str) -> None:
    """Delete a text and its catalog item. Its lessons must be deleted first.

    Args:
        conn: Database connection.
        article_id: Article id.
    """
    _forget_failures(conn, article_id)
    conn.execute("DELETE FROM catalog_items WHERE article_id = ?", (article_id,))
    conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))


def _forget_failures(conn: sqlite3.Connection, article_id: str) -> None:
    conn.execute(
        "DELETE FROM part_failures "
        "WHERE item_id IN (SELECT id FROM catalog_items WHERE article_id = ?)",
        (article_id,),
    )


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
