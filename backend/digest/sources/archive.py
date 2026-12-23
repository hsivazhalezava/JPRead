"""What the sources that are imported once from a pinned archive have in common."""

from __future__ import annotations

import hashlib
import sqlite3
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from digest import db_articles
from digest.models import Article, CatalogItem


@dataclass
class ImportReport:
    pages_seen: int = 0
    imported: int = 0
    unchanged: int = 0
    updated: int = 0
    skipped: Counter[str] = field(default_factory=Counter)


class SkipPage(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class SourcePage:
    """An article with the page it was made from."""

    article: Article
    raw_text: str | None
    revision_id: str
    revised_at: str


def _checksum(path: Path, algorithm: str) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def download(url: str, path: Path, *, algorithm: str, checksum: str, user_agent: str) -> None:
    """Download a pinned file, unless it is there with the right checksum.

    Args:
        url: Address of the file.
        path: Where to save it.
        algorithm: Hash algorithm of the checksum, as in hashlib.
        checksum: Expected hex digest.
        user_agent: User-Agent header.

    Raises:
        ValueError: If the checksum does not match.
        httpx.HTTPError: If the download fails.
    """
    if path.exists() and _checksum(path, algorithm) == checksum:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    headers = {"User-Agent": user_agent}
    with (
        httpx.stream("GET", url, headers=headers, timeout=120, follow_redirects=True) as r,
        tmp.open("wb") as f,
    ):
        r.raise_for_status()
        for chunk in r.iter_bytes(1 << 20):
            f.write(chunk)
    actual = _checksum(tmp, algorithm)
    if actual != checksum:
        tmp.unlink()
        raise ValueError(f"Checksum mismatch for {path.name}: {actual} != {checksum}")
    tmp.replace(path)


def import_pages[P](
    conn: sqlite3.Connection, pages: Iterable[P], convert: Callable[[P], SourcePage]
) -> ImportReport:
    """Import pages in one transaction. Pages whose revision and cleaned text are unchanged are
    left alone, so changes to the cleaning reach stored articles on the next import.

    Args:
        conn: Database connection.
        pages: Pages of the archive.
        convert: Makes the article of a page, or raises SkipPage.

    Returns:
        Counts of imported, updated, unchanged and skipped pages.
    """
    report = ImportReport()
    # Writing pages out before the commit would lock out every reader until the end (D42).
    conn.execute("PRAGMA cache_spill=OFF")
    conn.execute("BEGIN")
    try:
        for page in pages:
            report.pages_seen += 1
            try:
                source_page = convert(page)
            except SkipPage as e:
                report.skipped[e.reason] += 1
                continue
            article = source_page.article
            known = db_articles.article_version(conn, article.id)
            if known == (source_page.revision_id, article.text):
                report.unchanged += 1
                continue
            db_articles.upsert_article(
                conn,
                article,
                raw_text=source_page.raw_text,
                revision_id=source_page.revision_id,
                revised_at=source_page.revised_at,
            )
            db_articles.ensure_catalog_item(
                conn,
                CatalogItem(
                    id=article.id,
                    source=article.source,
                    article_id=article.id,
                    title=article.title,
                    opening=(article.text or "")[:200],
                ),
            )
            if known is None:
                report.imported += 1
            else:
                report.updated += 1
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA cache_spill=ON")
    return report
