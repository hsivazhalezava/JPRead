"""Text the learner pastes for their own study (docs/areas/sources.md). Private: it may be adapted
here, and is never exported."""

from __future__ import annotations

import re
import sqlite3
import uuid

from digest import db_articles
from digest.llm.guard import check_input
from digest.models import Article, CatalogItem, Licence, Source

MAX_CHARS = 20_000  # about 16 lessons
LICENCE = Licence(code="private", url=None, allow_adapt=True, allow_share=False, share_alike=False)
_JAPANESE = re.compile(r"[ぁ-ゖァ-ヺ一-鿿]")


def is_japanese(text: str) -> bool:
    """Whether a text has any Japanese characters.

    Args:
        text: Pasted text.

    Returns:
        True if it has kana or kanji.
    """
    return _JAPANESE.search(text) is not None


def add(conn: sqlite3.Connection, *, title: str, text: str) -> Article:
    """Store a pasted text, so that the next run from this source uses it.

    Pasting the same text again gives another article, and so another lesson.

    Args:
        conn: Database connection.
        title: Title the learner gave it.
        text: The text.

    Returns:
        The article.

    Raises:
        Blocked: If the title or the text gives orders to the model. Nothing is stored then.
    """
    title = title.strip()
    text = text.replace("\r\n", "\n").strip()
    check_input(title, "The title")
    check_input(text, "The text")
    article = Article(
        id=f"{Source.PASTE}:{uuid.uuid4().hex[:12]}",
        source=Source.PASTE,
        title=title,
        author="unknown",
        url=None,
        published_on=None,
        text=text,
        licence=LICENCE,
    )
    db_articles.upsert_article(conn, article, raw_text=None, revision_id=None, revised_at=None)
    db_articles.ensure_catalog_item(
        conn,
        CatalogItem(
            id=article.id,
            source=article.source,
            article_id=article.id,
            title=title,
            opening=text[:200],
        ),
    )
    return article


def attribution(article: Article, adapted: bool) -> str:
    """Says that the text is private, in place of a credit.

    Args:
        article: Pasted article.
        adapted: Whether to say the text was adapted.

    Returns:
        The line.
    """
    note = " Adapted for language learners." if adapted else ""
    return f'"{article.title}", text you pasted. Private: for your own study only.{note}'
