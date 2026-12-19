"""SCP Foundation Japan, imported once from a pinned Hugging Face dataset (SPEC 4.2,
docs/decisions.md D30). Wikidot itself is never fetched.

Only original Japanese Tales and SCP articles are taken. The text is made from the wikitext,
because the dataset's plain text still has credit boxes, styles and template variables. A page
with markup that cannot be turned into text is skipped, not patched.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq
from pydantic import BaseModel, TypeAdapter

from digest.models import Article, Exclusion, Licence, Source
from digest.sources.archive import ImportReport, SkipPage, SourcePage, download, import_pages
from digest.text import char_count, escaped_ruby

SOURCE = Source.SCP_JP

REVISION = "88f05bf854018e4d4e1e7a451aa3dd53949cbed2"  # snapshot of 2026-11-24
DATASET_URL = "https://huggingface.co/datasets/TeamDelta/scp-wiki-jp/resolve"
# File name -> SHA-256 (the LFS object id on Hugging Face).
FILES: dict[str, str] = {
    "train-00000-of-00008.parquet": (
        "4e963536b08938603e9a4f44fec53259de3f305cbe0b7ab274a3eab397dfa0c8"
    ),
    "train-00001-of-00008.parquet": (
        "437b9ddcdcaeb3b2b110fff3a622e6888aa715987d13687fdb083595e4dbf49b"
    ),
    "train-00002-of-00008.parquet": (
        "0a26632f0e1b895b41984c4182270f1bb35e6bf4f47d934a205336ccf3b415ab"
    ),
    "train-00003-of-00008.parquet": (
        "fca9fab7ad1f299275774476190dd039b080d451ddcde077567b05acfdbe3ce2"
    ),
    "train-00004-of-00008.parquet": (
        "3c573905f726a99807dcdb61c0f76ad06545d5551b25ee82d21ff2e485738fa6"
    ),
    "train-00005-of-00008.parquet": (
        "6923507cb7da49090ebf58f1714d603a67c4dfcce781b057d645bd7f5a80b1d4"
    ),
    "train-00006-of-00008.parquet": (
        "086e287e29e41565a2dd5a6c89b6f1036d325315eb434151165cd3ce606a40f9"
    ),
    "train-00007-of-00008.parquet": (
        "01dc47946a18e7bc8bfa728c807e0c189e89020cc36595f5e519303773fc97e9"
    ),
}

# The licence of the wiki. Some authors release a page under 4.0, with a line in its credit box.
LICENCE = Licence(
    code="CC-BY-SA-3.0",
    url="https://creativecommons.org/licenses/by-sa/3.0/",
    allow_adapt=True,
    allow_share=True,
    share_alike=True,
)
LICENCE_4 = LICENCE.model_copy(
    update={
        "code": "CC-BY-SA-4.0",
        "url": "https://creativecommons.org/licenses/by-sa/4.0/",
    }
)
_DECLARES_4 = re.compile(r"\[\[include\s+\S*credit:cc4\b", re.I)
MIN_CHARS = 300

# The pictures carry the story.
ARTWORK_TAGS = {"アートワーク", "漫画"}
# Jokes are full of broken and playful Japanese. Their page names end in -j.
JOKE_TAG = "ジョーク"
# The wiki's own content warnings. The curator finds what is not tagged.
CONTENT_TAGS: dict[str, Exclusion] = {"性的": "sexual_content", "アダルト": "sexual_content"}

_COMMENT = re.compile(r"\[!--.*?--\]", re.S)
# Content that is built by the wiki or shown on demand, so the wikitext does not hold it as text.
_UNSUPPORTED = re.compile(
    r"\[\[\s*(?:module\s+(?!css\b|rate\b)|html\b|iframe\b|embed|tabview\b|code\b|math\b)", re.I
)
_ESCAPE = re.compile(r"@@(.*?)@@")
_PAGE_LINK = re.compile(r"\[\[\[([^\[\]]*)\]\]\]")
_USER = re.compile(r"\[\[\*?user\s+([^\]]+)\]\]", re.I)
_ANCHOR = re.compile(r"\[\[#[^\]]*\]\]")
_CREDITS = re.compile(
    r"\[\[include\s+\S*(?:credit|info):start\b.*?\[\[include\s+\S*(?:credit|info):end\b[^\]]*\]\]",
    re.S | re.I,
)
# Credits of the pictures, which are not imported.
_LICENCE_BOX = re.compile(
    r"\[\[include\s+\S*license-box\b(?!-).*?\[\[include\s+\S*license-box-end\b[^\]]*\]\]",
    re.S | re.I,
)
_HIDDEN = re.compile(
    r"\[\[div_?\s[^\]]*display:\s*none[^\]]*\]\](?:(?!\[\[/?div).)*\[\[/div\]\]", re.S | re.I
)
_STYLE = re.compile(r"\[\[module\s+css\b.*?\[\[/module\]\]", re.S | re.I)
# A word and the reading above it. Often it is not the plain reading but has a meaning of its own.
# The word is left out of the match when it has markup of its own, and only the reading is found.
_RUBY = re.compile(
    r'(?:\[\[span\s+class="(?:[\w-]+ )*ruby"\]\]((?:(?!\[\[/?span).)*))?'
    r'\[\[span\s+class="rt"\]\](.*?)\[\[/span\]\](?(1)\s*\[\[/span\]\])',
    re.S | re.I,
)
_FOOTNOTE = re.compile(r"\[\[footnote\]\](.*?)\[\[/footnote\]\]", re.S | re.I)
_DROPPED = re.compile(
    r"\[\[(?:include|module\s+rate|footnoteblock|[=<>]?image)\b(?:(?!\]\]).)*\]\]", re.S | re.I
)
# Layout tags, with their text kept. The first kind starts on a new line, the second does not.
_BLOCK_TAG = re.compile(
    r"\[\[/?\s*(?:div_?|collapsible|table|row|cell|hcell|ul|ol|li|note|==|=|<|>)"
    r"(?=[\s\]])(?:(?!\]\]).)*\]\]",
    re.S | re.I,
)
_INLINE_TAG = re.compile(r"\[\[/?\s*(?:span_?|size|a_?)(?=[\s\]])(?:(?!\]\]).)*\]\]", re.S | re.I)
# [http://... label], [/page label] and [#anchor label]. Other single brackets are text.
_URL_LINK = re.compile(r"\[\*?(?:https?://|/|#)[^\s\]]*(?:\s+([^\]]*))?\]")
_FORMATTING = tuple(
    re.compile(p)
    for p in (
        r"\*\*(.*?)\*\*",
        r"(?<!:)//(.*?)(?<!:)//",
        r"__(.*?)__",
        r"(?<!-)--(?!-)(.+?)(?<!-)--(?!-)",
        r"\^\^(.*?)\^\^",
        r",,(.*?),,",
        r"\{\{(.*?)\}\}",
        r"##[^|#\n]*\|(.*?)##",
    )
)
_LEFTOVER_MARKUP = ("[[", "]]", "%%", "{$")
_QUOTE = re.compile(r"^(?:>\s*)+")
_RULE = re.compile(r"(?:-{4,}|={4,}|~{3,}|_)")
_LINE_PREFIX = re.compile(r"^(?:\++\*?\s+|[*#]\s+|=(?:\s+|$))")
# What is left of formatting that spans several lines. The // of an address stays.
_UNPAIRED = re.compile(r"\*\*|@@|##(?:[^|\n]*\|)?|(?<![:/])//")


class Page(BaseModel):
    """The columns of the dataset that the import reads."""

    url: str
    page_name: str
    title: str | None
    alternate_titles: list[str] | None
    tags: list[str] | None
    created_by: str | None
    created_at: str | None
    attributions: str | None  # JSON list of {type, user}
    lastmod: str
    raw_source: str | None


class _Attribution(BaseModel):
    type: str
    user: str


_ATTRIBUTIONS = TypeAdapter(list[_Attribution])


# --- download -----------------------------------------------------------------------------------


def ensure_dataset(downloads_dir: Path, user_agent: str) -> Path:
    """Download the pinned dataset once. A file with the right checksum is never fetched again.

    Args:
        downloads_dir: Downloads directory.
        user_agent: User-Agent header.

    Returns:
        Directory with the Parquet files.

    Raises:
        ValueError: If a checksum does not match.
        httpx.HTTPError: If a download fails.
    """
    directory = downloads_dir / "scp" / REVISION
    for name, sha256 in FILES.items():
        url = f"{DATASET_URL}/{REVISION}/data/{name}"
        download(url, directory / name, algorithm="sha256", checksum=sha256, user_agent=user_agent)
    return directory


# --- parsing ------------------------------------------------------------------------------------


def iter_pages(directory: Path) -> Iterator[Page]:
    """Stream pages from the Parquet files.

    Args:
        directory: Directory with the files.

    Yields:
        Every page of the dataset.
    """
    for path in sorted(directory.glob("*.parquet")):
        with pq.ParquetFile(path) as f:
            for batch in f.iter_batches(batch_size=500, columns=list(Page.model_fields)):
                for row in batch.to_pylist():
                    yield Page.model_validate(row)


def _clean_line(line: str) -> str:
    # Quotes first: tables, rules and headings are often inside them.
    line = _QUOTE.sub("", line.strip())
    if _RULE.fullmatch(line):
        return ""
    if "||" in line:  # table row
        cells = (cell.lstrip("~<>= ").strip() for cell in line.split("||"))
        line = " ".join(cell for cell in cells if cell)
    line = _LINE_PREFIX.sub("", line)
    for pattern in _FORMATTING:
        line = pattern.sub(r"\1", line)
    return _UNPAIRED.sub("", line).removesuffix(" _").strip()


def _ruby(match: re.Match[str]) -> str:
    """Emphasis dots and empty readings are dropped."""
    word, reading = match[1] or "", match[2].strip()
    if not re.search(r"\w", reading):
        return word
    space = word[: len(word) - len(word.lstrip())]  # stays outside, where lines are stripped
    return space + escaped_ruby(word.strip(), reading)


def _without_backlinks(hidden: re.Match[str]) -> str:
    """Hidden links only tell the wiki which pages are related. Other hidden blocks stay: some
    stories show them on a click."""
    return "" if "[[[" in hidden[0] else hidden[0]


def clean_wikitext(text: str) -> str:
    """Page body as plain text: one line per line of the page, blank lines between paragraphs.

    Removes comments, styles, credit and licence boxes, ratings, images, hidden links, components
    and layout tags. Keeps the text of collapsible blocks and tables, and puts footnotes in
    brackets where they are. A word with a ruby reading is marked, see digest.text.

    Args:
        text: Wikidot markup.

    Returns:
        Plain text.

    Raises:
        SkipPage: If the page has markup that cannot be turned into text.
    """
    text = _COMMENT.sub("", text.replace("\r\n", "\n"))
    if _UNSUPPORTED.search(text):
        raise SkipPage("unsupported_markup")
    text = _ESCAPE.sub(r"\1", text)
    text = _LICENCE_BOX.sub("", text)
    text = _HIDDEN.sub(_without_backlinks, text)
    # Links and user names first: they sit inside other blocks and end in brackets too.
    text = _PAGE_LINK.sub(lambda m: m[1].split("|")[-1].strip().lstrip("*"), text)
    text = _USER.sub(r"\1", text)
    text = _ANCHOR.sub("", text)
    text = _CREDITS.sub("", text)
    text = _STYLE.sub("", text)
    text = _FOOTNOTE.sub(lambda m: f"（{m[1].strip()}）", text)
    text = _RUBY.sub(_ruby, text)
    text = _DROPPED.sub("", text)
    text = _BLOCK_TAG.sub("\n", text)
    text = _INLINE_TAG.sub("", text)
    text = _URL_LINK.sub(lambda m: m[1] or "", text)
    plain = "\n".join(_clean_line(line) for line in text.split("\n"))
    if any(marker in plain for marker in _LEFTOVER_MARKUP):
        raise SkipPage("unsupported_markup")
    return re.sub(r"\n{3,}", "\n\n", plain).strip()


def _authors(page: Page) -> str:
    """Names to credit: the listed authors, or else who submitted the page."""
    listed = _ATTRIBUTIONS.validate_json(page.attributions or "[]")
    names = [a.user for a in listed if a.type == "AUTHOR"] or [a.user for a in listed]
    return ", ".join(dict.fromkeys(names)) or page.created_by or ""


def to_article(page: Page) -> Article:
    """Turn a dataset page into an article.

    Args:
        page: Dataset page.

    Returns:
        The article.

    Raises:
        SkipPage: With the reason the page cannot be used.
    """
    tags = set(page.tags or [])
    if "jp" not in tags or not tags & {"tale", "scp"}:
        raise SkipPage("not_original_japanese")
    if tags & ARTWORK_TAGS:
        raise SkipPage("artwork")
    if JOKE_TAG in tags or page.page_name.endswith("-j"):
        raise SkipPage("joke")
    if not page.title:
        raise SkipPage("no_title")
    author = _authors(page)
    if not author:
        raise SkipPage("no_author")
    body = clean_wikitext(page.raw_source or "")
    if char_count(body) < MIN_CHARS:
        raise SkipPage("stub")
    subtitle = next((t for t in page.alternate_titles or [] if t != page.title), None)
    return Article(
        id=f"{SOURCE}:{page.page_name}",
        source=SOURCE,
        title=f"{page.title} - {subtitle}" if subtitle else page.title,
        author=author,
        url=page.url,
        published_on=date.fromisoformat(page.created_at[:10]) if page.created_at else None,
        text=body,
        licence=LICENCE_4 if _DECLARES_4.search(page.raw_source or "") else LICENCE,
        content_tags=sorted({CONTENT_TAGS[t] for t in tags & CONTENT_TAGS.keys()}),
    )


def attribution(article: Article, adapted: bool) -> str:
    """Credit line required by CC BY-SA. An adaptation may use a later version of the licence,
    and a lesson uses 4.0, like the dataset (docs/decisions.md D30).

    Args:
        article: SCP work.
        adapted: Whether to say the text was adapted.

    Returns:
        The credit line.
    """
    note = (
        " Adapted for language learners; this version is CC BY-SA 4.0 "
        "(https://creativecommons.org/licenses/by-sa/4.0/)."
        if adapted
        else ""
    )
    licence = article.licence.code.replace("CC-BY-SA-", "CC BY-SA ")
    return (
        f'"{article.title}" by {article.author}, SCP財団 日本語版 (SCP Foundation Japan), '
        f"{article.url}, {licence} ({article.licence.url}).{note}"
    )


# --- import -------------------------------------------------------------------------------------


def import_dataset(conn: sqlite3.Connection, directory: Path) -> ImportReport:
    """Import the dataset. See archive.import_pages.

    Args:
        conn: Database connection.
        directory: Directory with the Parquet files.

    Returns:
        Counts of imported, updated, unchanged and skipped pages.
    """
    return import_pages(
        conn,
        iter_pages(directory),
        lambda page: SourcePage(to_article(page), page.raw_source, page.lastmod, page.lastmod),
    )
