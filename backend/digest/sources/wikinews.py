"""Japanese Wikinews, imported once from the official dump (SPEC 4.1, docs/decisions.md D3, D4).

The wiki is closed and read-only, so one pinned dump is the whole archive. The dump is
downloaded once, verified by SHA-1, and never fetched again.
"""

from __future__ import annotations

import bz2
import contextlib
import hashlib
import re
import sqlite3
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import quote
from xml.etree.ElementTree import iterparse

import httpx
import mwparserfromhell
from mwparserfromhell.nodes import Comment, Heading, Tag, Template, Wikilink

from digest import db
from digest.models import Article, CatalogItem, Licence, Source
from digest.text import char_count

SOURCE = Source.WIKINEWS

# Pinned dumps: date -> (file name, SHA-1 published in dumpstatus.json).
DUMPS: dict[str, tuple[str, str]] = {
    "20261201": (
        "jawikinews-20261201-pages-articles.xml.bz2",
        "22e0f2bb5bd49ad52853fb498cfaafa9491bef3f",
    ),
}
DUMP_URL = "https://dumps.wikimedia.org/jawikinews"

LICENCE = Licence(
    code="CC-BY-4.0",
    url="https://creativecommons.org/licenses/by/4.0/",
    allow_adapt=True,
    allow_share=True,
    share_alike=False,
)
AUTHOR = "ウィキニュースの寄稿者 (Wikinews contributors)"
# No source states the licence of ja text from before this date, so those articles are skipped.
LICENCE_START = date(2005, 9, 25)
MIN_CHARS = 300

PUBLISHED_TEMPLATES = {"公開中", "アーカイブ済", "自動アーカイブ済"}
UNPUBLISHED_TEMPLATES = {"査読中", "執筆中", "編集中", "削除依頼", "即時削除"}
DATE_TEMPLATE = "日付"
# Everything from the first of these headings on is sources, links or notes.
TAIL_HEADINGS = (
    "出典",
    "情報源",
    "関連記事",
    "関連ニュース",
    "関連項目",
    "外部リンク",
    "脚注",
    "参考",
)
DROP_LINK_PREFIXES = (
    "image:",
    "file:",
    "ファイル:",
    "画像:",
    "category:",
    "カテゴリ:",
    "media:",
    "メディア:",
)
DROP_TAGS = {"ref", "references", "gallery", "table", "math", "score", "timeline", "imagemap"}
# Malformed wikitext that the parser cannot clean; such pages are skipped, not patched.
LEFTOVER_MARKUP = ("{{", "}}", "[[", "]]", "|thumb", "thumb|")
# Stands in for a list marker, which strip_code would drop.
_LIST_ITEM = "\ue000"
_MAGIC_WORD = re.compile(r"__[^\W_]+__")  # __NOTOC__ and similar
_EMPTY_BRACKETS = re.compile(r"[（(]\s*[）)]")  # left behind by removed templates and links

_NS = "{http://www.mediawiki.org/xml/export-0.11/}"
_DATE_RE = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")


@dataclass
class RawPage:
    page_id: str
    title: str
    ns: str
    redirect: bool
    revision_id: str
    revised_at: str
    text: str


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


# --- download -----------------------------------------------------------------------------------


def sha1_of(path: Path) -> str:
    """SHA-1 of a file, read in chunks.

    Args:
        path: File to hash.

    Returns:
        Hex digest.
    """
    h = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dump(downloads_dir: Path, dump_date: str, user_agent: str) -> Path:
    """Download the pinned dump once. A file with the right checksum is never fetched again.

    Args:
        downloads_dir: Downloads directory.
        dump_date: Key in DUMPS.
        user_agent: User-Agent header.

    Returns:
        Path of the dump.

    Raises:
        ValueError: If the date is not pinned or the checksum does not match.
        httpx.HTTPError: If the download fails.
    """
    if dump_date not in DUMPS:
        raise ValueError(f"No pinned Wikinews dump for {dump_date}. Known: {sorted(DUMPS)}")
    file_name, expected_sha1 = DUMPS[dump_date]
    path = downloads_dir / file_name
    if path.exists() and sha1_of(path) == expected_sha1:
        return path

    downloads_dir.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    url = f"{DUMP_URL}/{dump_date}/{file_name}"
    with (
        httpx.stream("GET", url, headers={"User-Agent": user_agent}, timeout=120) as r,
        tmp.open("wb") as f,
    ):
        r.raise_for_status()
        for chunk in r.iter_bytes(1 << 20):
            f.write(chunk)
    actual = sha1_of(tmp)
    if actual != expected_sha1:
        tmp.unlink()
        raise ValueError(f"Checksum mismatch for {file_name}: {actual} != {expected_sha1}")
    tmp.replace(path)
    return path


# --- parsing ------------------------------------------------------------------------------------


def iter_pages(path: Path) -> Iterator[RawPage]:
    """Stream pages from a pages-articles dump.

    Args:
        path: .xml or .xml.bz2 file.

    Yields:
        Every page, whatever its namespace.
    """
    opener = bz2.open if path.suffix == ".bz2" else open
    with opener(path, "rb") as f:
        for _, el in iterparse(f, events=("end",)):
            if el.tag != _NS + "page":
                continue
            rev = el.find(_NS + "revision")
            yield RawPage(
                page_id=el.findtext(_NS + "id") or "",
                title=el.findtext(_NS + "title") or "",
                ns=el.findtext(_NS + "ns") or "",
                redirect=el.find(_NS + "redirect") is not None,
                revision_id=(rev.findtext(_NS + "id") if rev is not None else "") or "",
                revised_at=(rev.findtext(_NS + "timestamp") if rev is not None else "") or "",
                text=(rev.findtext(_NS + "text") if rev is not None else "") or "",
            )
            el.clear()


def _template_name(t: Template) -> str:
    return str(t.name).strip()


def parse_published_on(code: mwparserfromhell.wikicode.Wikicode) -> date | None:
    """Read the date from the 日付 template.

    Args:
        code: Parsed page.

    Returns:
        The date, or None if missing or invalid.
    """
    for t in code.filter_templates(recursive=False):
        if _template_name(t) == DATE_TEMPLATE and t.params:
            m = _DATE_RE.search(str(t.params[0].value))
            if m:
                try:
                    return date(int(m[1]), int(m[2]), int(m[3]))
                except ValueError:
                    return None
    return None


def publication_status(code: mwparserfromhell.wikicode.Wikicode) -> str:
    """Publication status from the page's templates.

    Args:
        code: Parsed page.

    Returns:
        "published", "unpublished" or "unknown".
    """
    names = {_template_name(t) for t in code.filter_templates(recursive=False)}
    if names & UNPUBLISHED_TEMPLATES:
        return "unpublished"
    if names & PUBLISHED_TEMPLATES:
        return "published"
    return "unknown"


def _droppable(node: object) -> bool:
    if isinstance(node, (Template, Comment)):
        return True
    if isinstance(node, Tag):
        return str(node.tag).lower() in DROP_TAGS
    if isinstance(node, Wikilink):
        return str(node.title).strip().lower().startswith(DROP_LINK_PREFIXES)
    return False


def _cut_tail(code: mwparserfromhell.wikicode.Wikicode) -> None:
    """Remove the first sources/related/links heading and everything after it."""
    for heading in code.filter_headings(recursive=False):
        if str(heading.title).strip().startswith(TAIL_HEADINGS):
            for node in list(code.nodes[code.index(heading) :]):
                code.remove(node)
            return


def _drop_nodes(code: mwparserfromhell.wikicode.Wikicode) -> None:
    for node in list(code.nodes):
        if isinstance(node, Heading) or _droppable(node):
            code.remove(node)
    # Nested leftovers: a template inside a tag, an image inside a link, and so on.
    for node in code.filter(recursive=True):
        if _droppable(node):
            with contextlib.suppress(ValueError):  # already removed with its parent
                code.remove(node)


def _join_lines(plain: str) -> str:
    """Join the lines of a paragraph, and keep list items on their own lines."""
    paragraphs = [""]
    after_item = False
    for line in plain.splitlines():
        line = line.strip()
        if line.startswith(("{|", "|}", "|-", "!")):  # remaining wiki table syntax
            continue
        is_item = line.startswith((_LIST_ITEM, "*", "#", ":", ";"))
        line = re.sub(rf"^[*#:;{_LIST_ITEM}]+\s*", "", line).replace(_LIST_ITEM, "")
        if not line:
            paragraphs.append("")
        elif paragraphs[-1] and (is_item or after_item):
            paragraphs[-1] += f"\n{line}"
        else:
            paragraphs[-1] += line
        after_item = is_item
    return "\n\n".join(p for p in paragraphs if p)


def clean_wikitext(text: str) -> str:
    """Article body as plain text: paragraphs separated by blank lines, list items on their
    own lines.

    Removes templates (infoboxes, sources, status, categories), images, references,
    comments, tables, magic words and everything from the sources/links section on.

    Args:
        text: Wikitext.

    Returns:
        Plain text.
    """
    code = mwparserfromhell.parse(text)

    _cut_tail(code)
    _drop_nodes(code)
    for tag in code.filter_tags(recursive=True, matches=lambda t: str(t.tag) in ("li", "dt", "dd")):
        if tag.wiki_markup:
            code.replace(tag, _LIST_ITEM)

    plain = code.strip_code(normalize=True, collapse=True, keep_template_params=False)
    plain = _MAGIC_WORD.sub("", plain)
    removed = 1
    while removed:  # brackets can be nested
        plain, removed = _EMPTY_BRACKETS.subn("", plain)
    return _join_lines(plain)


def page_url(title: str) -> str:
    """Public URL of a page.

    Args:
        title: Page title.

    Returns:
        The URL.
    """
    return "https://ja.wikinews.org/wiki/" + quote(title.replace(" ", "_"), safe="")


def history_url(title: str) -> str:
    """URL of a page's revision history, which lists its authors.

    Args:
        title: Page title.

    Returns:
        The URL.
    """
    return (
        "https://ja.wikinews.org/w/index.php?title="
        + quote(title.replace(" ", "_"), safe="")
        + "&action=history"
    )


def to_article(page: RawPage) -> Article:
    """Turn a dump page into an article.

    Args:
        page: Raw page.

    Returns:
        The article.

    Raises:
        SkipPage: With the reason the page cannot be used.
    """
    if page.ns != "0":
        raise SkipPage("not_article_namespace")
    if page.redirect:
        raise SkipPage("redirect")
    code = mwparserfromhell.parse(page.text)
    status = publication_status(code)
    if status == "unpublished":
        raise SkipPage("not_published")
    if status == "unknown":
        raise SkipPage("no_publication_status")
    published_on = parse_published_on(code)
    if published_on is None:
        raise SkipPage("no_date")
    if published_on < LICENCE_START:
        raise SkipPage("before_licence_date")
    body = clean_wikitext(page.text)
    if any(marker in body for marker in LEFTOVER_MARKUP):
        raise SkipPage("malformed_markup")
    if char_count(body) < MIN_CHARS:
        raise SkipPage("stub")
    return Article(
        id=f"{SOURCE}:{page.page_id}",
        source=SOURCE,
        title=page.title,
        author=AUTHOR,
        url=page_url(page.title),
        published_on=published_on,
        text=body,
        asset_urls={"history": history_url(page.title)},
        licence=LICENCE,
    )


def attribution(article: Article, adapted: bool) -> str:
    """Credit line required by CC BY 4.0.

    Args:
        article: Wikinews article.
        adapted: Whether to say the text was adapted.

    Returns:
        The credit line.
    """
    published = article.published_on.isoformat() if article.published_on else "date unknown"
    note = " Adapted for language learners." if adapted else ""
    return (
        f'"{article.title}", ウィキニュース (Wikinews, ja), {article.url}, '
        f"published {published}, by {article.author}, CC BY 4.0 "
        f"({article.licence.url}).{note}"
    )


# --- import -------------------------------------------------------------------------------------


def import_dump(conn: sqlite3.Connection, dump_path: Path) -> ImportReport:
    """Import a dump in one transaction. Pages whose revision and cleaned text are unchanged
    are left alone, so changes to the cleaning reach stored articles on the next import.

    Args:
        conn: Database connection.
        dump_path: Dump file.

    Returns:
        Counts of imported, updated, unchanged and skipped pages.
    """
    report = ImportReport()
    conn.execute("BEGIN")
    try:
        for page in iter_pages(dump_path):
            report.pages_seen += 1
            try:
                article = to_article(page)
            except SkipPage as e:
                report.skipped[e.reason] += 1
                continue
            known = db.article_version(conn, article.id)
            if known == (page.revision_id, article.text):
                report.unchanged += 1
                continue
            db.upsert_article(
                conn,
                article,
                raw_text=page.text,
                revision_id=page.revision_id,
                revised_at=page.revised_at,
            )
            db.ensure_catalog_item(
                conn,
                CatalogItem(
                    id=article.id,
                    source=SOURCE,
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
    return report
