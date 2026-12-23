"""Tadoku graded books, from the list on tadoku.org (docs/areas/sources.md, D29).

One page lists every free book. It is stored and read again only when it is old or used up. Of a
book's own page, only that of the book being opened is read.

The licence is CC BY-NC-ND: the files are shown exactly as downloaded. No text is taken out of
them, and nothing here goes to a model or the speech engine.
"""

from __future__ import annotations

import contextlib
import html
import re
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError

from digest import db_articles
from digest.models import Article, CatalogItem, ItemStatus, Licence, ListedBook, Source

SOURCE = Source.TADOKU
PUBLISHER = "NPO多言語多読"
LICENCE = Licence(
    code="CC-BY-NC-ND-4.0",
    url="https://creativecommons.org/licenses/by-nc-nd/4.0/",
    allow_adapt=False,
    allow_share=False,
    share_alike=False,
)
LIST_URL = "https://tadoku.org/japanese/free-books/"
BOOK_URL = "https://tadoku.org/japanese/book/{id}/"
PAUSE_SECONDS = 2.0  # between two requests to the site
LIST_MAX_AGE = timedelta(days=30)
USED_UP_MAX_AGE = timedelta(days=1)  # when no unread book is left, look for new ones sooner
MAX_PAGES = 3  # book pages read for one lesson, if the first ones cannot be used

_LICENCE_NOTICE = "creativecommons.org/licenses/by-nc-nd/4.0"
_FILES = r"^https://tadoku\.org/japanese/wp-content/uploads/[\w-]+"
_MAGIC = {".pdf": (b"%PDF-",), ".mp3": (b"ID3", b"\xff")}
_last_request = 0.0
_downloads = threading.Lock()


class SourceError(Exception):
    """A book could not be read or downloaded. The message is for the learner."""

    def __init__(self, message: str, *, gone: bool = False) -> None:
        """Create the error.

        Args:
            message: What went wrong.
            gone: The site no longer has it, so trying again will not help.
        """
        super().__init__(message)
        self.gone = gone


class BookUnusable(Exception):
    """A book's page has no licence notice, credits or PDF, or is gone."""


class TadokuBook(BaseModel):
    """A book with what its own page adds."""

    id: int
    title: str
    level: int
    credits: str = Field(min_length=1)
    pdf: str = Field(pattern=_FILES + r"\.pdf$")
    audio: str = Field(pattern=_FILES + r"\.mp3$")


# --- requests -----------------------------------------------------------------------------------


def _wait() -> None:
    """Keep requests PAUSE_SECONDS apart."""
    global _last_request
    time.sleep(max(0.0, _last_request + PAUSE_SECONDS - time.monotonic()))
    _last_request = time.monotonic()


def _source_error(e: httpx.HTTPError, url: str) -> SourceError:
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        return SourceError(f"tadoku.org answered {code} for {url}", gone=code in (404, 410))
    return SourceError(f"Could not reach tadoku.org: {type(e).__name__}: {e}")


def _page(url: str, user_agent: str) -> str:
    _wait()
    try:
        r = httpx.get(url, headers={"User-Agent": user_agent}, timeout=60)
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise _source_error(e, url) from None
    return r.text


def _download(url: str, path: Path, user_agent: str) -> None:
    _wait()
    tmp = path.with_suffix(path.suffix + ".part")
    try:
        with httpx.stream("GET", url, headers={"User-Agent": user_agent}, timeout=60) as r:
            r.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in r.iter_bytes(1 << 16):
                    f.write(chunk)
        with tmp.open("rb") as f:
            if not f.read(8).startswith(_MAGIC[path.suffix]):
                raise SourceError(f"tadoku.org did not send a {path.suffix} file for {url}")
        tmp.replace(path)
    except httpx.HTTPError as e:
        raise _source_error(e, url) from None
    finally:
        tmp.unlink(missing_ok=True)


def fetch_file(url: str, path: Path, user_agent: str) -> None:
    """Download a file of a book, unless it is already there.

    One at a time: a browser can ask for a missing file several times at once.

    Args:
        url: Address of the file.
        path: Where to keep it.
        user_agent: User-Agent header.

    Raises:
        SourceError: If the download fails.
    """
    with _downloads:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            _download(url, path, user_agent)


# --- pages --------------------------------------------------------------------------------------


def _text(fragment: str) -> str:
    """Text of an HTML fragment, without its furigana."""
    plain = re.sub(r"<rt>.*?</rt>|<[^>]+>", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(plain)).strip()


def parse_list(page: str) -> list[ListedBook]:
    """Books on the list page that are under CC BY-NC-ND 4.0, in its order.

    Args:
        page: HTML of LIST_URL.

    Returns:
        The books. Those of level "Start", which is below 0, are left out, and so is an entry
        without a title or with a level that does not exist.
    """
    books = []
    for block in page.split("freebooks-book-item")[1:]:
        level = re.search(r'data-level="l(\d)"', block)
        # New books have a badge before the link.
        link = re.search(
            r'class="bl-title">(?:(?!</div>).)*?<a href="[^"]*/book/(\d+)/">(.*?)</a>', block, re.S
        )
        if level is None or link is None or _LICENCE_NOTICE not in html.unescape(block):
            continue
        with contextlib.suppress(ValidationError):
            books.append(
                ListedBook(
                    id=link[1],
                    title=_text(link[2]),
                    level=level[1],
                    narrated="book-search?attr=030" in block,  # the "audio available" icon
                )
            )
    return books


def parse_book(page: str, listed: ListedBook) -> TadokuBook:
    """Credits and files from a book's own page.

    Args:
        page: HTML of the book's page.
        listed: The book, from the list.

    Returns:
        The book.

    Raises:
        BookUnusable: If the licence notice, the credits, the PDF or the narration is missing.
    """
    if _LICENCE_NOTICE not in page:
        raise BookUnusable("its page has no CC BY-NC-ND 4.0 notice")
    author = re.search(r'class\s*=\s*"bd-author">(.*?)</div>', page, re.S)
    credits = [_text(li) for li in re.findall(r"<li>(.*?)</li>", author[1], re.S)] if author else []
    # 電子本 is the PDF for the screen. The other one is laid out for printing a booklet.
    pdf = re.search(r'<a href="([^"]+\.pdf)"[^>]*>(?:(?!</a>).)*電子本', page, re.S)
    audio = re.search(r'<a href="([^"]+\.mp3)"', page)
    try:
        return TadokuBook(
            id=listed.id,
            title=listed.title,
            level=listed.level,
            credits="、".join(filter(None, credits)),
            pdf=pdf[1] if pdf else "",
            audio=audio[1] if audio else "",
        )
    except ValidationError as e:
        missing = ", ".join(str(error["loc"][0]) for error in e.errors())
        raise BookUnusable(f"not found on its page: {missing}") from None


# --- choosing -----------------------------------------------------------------------------------


def _refresh_list(conn: sqlite3.Connection, user_agent: str, now: datetime) -> None:
    books = parse_list(_page(LIST_URL, user_agent))
    if not any(b.narrated for b in books):
        raise SourceError(
            f"No books with narration found on {LIST_URL}. Its layout may have changed."
        )
    db_articles.replace_tadoku_books(conn, books, listed_at=now.isoformat())


def _store(conn: sqlite3.Connection, book: ListedBook | TadokuBook) -> Article:
    """Store the book as an article with a catalog item, which tracks whether it is used."""
    found = isinstance(book, TadokuBook)
    article = Article(
        id=f"{SOURCE}:{book.id}",
        source=SOURCE,
        title=book.title,
        author=book.credits if found else PUBLISHER,
        url=BOOK_URL.format(id=book.id),
        published_on=None,
        text=None,
        asset_urls={"pdf": book.pdf, "audio": book.audio} if found else {},
        licence=LICENCE,
    )
    db_articles.upsert_article(conn, article, raw_text=None, revision_id=None, revised_at=None)
    db_articles.ensure_catalog_item(
        conn,
        CatalogItem(
            id=article.id, source=SOURCE, article_id=article.id, title=article.title, opening=""
        ),
    )
    return article


def choose(
    conn: sqlite3.Connection,
    *,
    start_level: int,
    user_agent: str,
    progress: Callable[[str], None],
    now: datetime | None = None,
) -> tuple[TadokuBook, Article] | None:
    """The next unread book with narration, easiest first.

    A book that cannot be used is skipped and not offered again, also when it is the last one.
    If MAX_PAGES in a row cannot be used, the site has probably changed, so none of them is
    ruled out.

    Args:
        conn: Database connection.
        start_level: Lowest Tadoku level to take.
        user_agent: User-Agent header.
        progress: Receives progress messages.
        now: Current time, for the age of the stored list.

    Returns:
        The book and its stored article, or None if no unread book is left.

    Raises:
        SourceError: If the site does not answer, or its pages cannot be understood.
    """
    now = now or datetime.now(UTC)
    stored = db_articles.tadoku_list_time(conn)
    max_age = (
        LIST_MAX_AGE
        if stored and db_articles.unread_tadoku_books(conn, start_level)
        else USED_UP_MAX_AGE
    )
    if stored is None or now - datetime.fromisoformat(stored) > max_age:
        try:
            _refresh_list(conn, user_agent, now)
        except SourceError as e:
            if stored is None:
                raise
            progress(f"pick_book: using the stored book list. {e}")

    skipped: list[ListedBook] = []
    chosen: tuple[TadokuBook, Article] | None = None
    for listed in db_articles.unread_tadoku_books(conn, start_level)[:MAX_PAGES]:
        try:
            page = _page(BOOK_URL.format(id=listed.id), user_agent)
            book = parse_book(page, listed)
        except (BookUnusable, SourceError) as e:
            if isinstance(e, SourceError) and not e.gone:
                raise
            progress(f'pick_book: skipping "{listed.title}": {e}')
            skipped.append(listed)
            continue
        chosen = book, _store(conn, book)
        break
    if len(skipped) == MAX_PAGES:
        raise SourceError(
            f"Could not use the pages of {len(skipped)} Tadoku books in a row. "
            "The layout of tadoku.org may have changed."
        )
    for bad in skipped:
        db_articles.update_catalog_item(conn, _store(conn, bad).id, status=ItemStatus.FAILED)
    return chosen


# --- lesson -------------------------------------------------------------------------------------


def attribution(article: Article) -> str:
    """Credit line required by CC BY-NC-ND 4.0.

    Args:
        article: Tadoku article.

    Returns:
        The credit line.
    """
    return (
        f'"{article.title}", {article.author}, {PUBLISHER}, {article.url}, '
        f"CC BY-NC-ND 4.0 ({LICENCE.url}). Shown unmodified."
    )


def fetch_files(book: TadokuBook, downloads_dir: Path, user_agent: str) -> tuple[Path, Path]:
    """Download a book's PDF and narration. A file that is already there is not fetched again.

    Args:
        book: The book.
        downloads_dir: Downloads directory.
        user_agent: User-Agent header.

    Returns:
        Paths of the PDF and of the narration.

    Raises:
        SourceError: If a download fails.
    """
    folder = downloads_dir / SOURCE
    pdf, audio = (folder / url.rsplit("/", 1)[1] for url in (book.pdf, book.audio))
    for url, path in ((book.pdf, pdf), (book.audio, audio)):
        fetch_file(url, path, user_agent)
    return pdf, audio
