from __future__ import annotations

import bz2
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from digest import db_articles
from digest.config import Settings
from digest.sources import wikinews as w

BODY = (
    "[[w:日本郵政|日本郵政]]（JP）は24日、再生紙はがきについて、古紙配合率の具体的な数値基準を"
    "撤廃すると発表した。<ref>{{出典・ウェブ|url=http://example.com|タイトル=x}}</ref>"
    "朝日新聞によると、JPに納入した全社が古紙配合率を偽装していた。\n\n"
    "毎日新聞によると、製紙会社は「品質と古紙の需給状況から40%は無理」と説明している。"
    "このため、JPは製紙会社が対応できる範囲の配合率を認めざるを得ないと判断した。"
)
# Long enough to pass the stub filter (300 characters).
WIKITEXT = f"""{{{{日付|2008年1月26日}}}}
[[Image:Postcard.jpg|thumb|右|はがき。[[w:郵便|郵便]]の例]]
{BODY}
<!-- 編集者向けのコメント -->
{BODY}

== 出典 ==
* {{{{出典・ウェブ|url=http://www.japanpost.jp/|タイトル=再生紙はがき|発行者=日本郵政|日付=2008年1月24日}}}}

{{{{Category-4|日本|経済|さいせいし}}}}
{{{{公開中}}}}
{{{{自動アーカイブ済}}}}
"""


def page(text: str = WIKITEXT, **kw: Any) -> w.RawPage:
    """A published dump page.

    Args:
        text: Wikitext.
        **kw: Overrides for RawPage fields.

    Returns:
        The page.
    """
    defaults = dict(
        page_id="42",
        title="再生紙表記を廃止―日本郵政",
        ns="0",
        redirect=False,
        revision_id="1001",
        revised_at="2008-02-01T00:00:00Z",
        text=text,
    )
    return w.RawPage(**{**defaults, **kw})


def test_list_items_stay_apart() -> None:
    text = w.clean_wikitext(
        "結果は次の通り。\n* 1位 山田\n* 2位 佐藤\n** 3位 鈴木\n以上。\n\n次の段\n落。"
    )
    assert text == "結果は次の通り。\n1位 山田\n2位 佐藤\n3位 鈴木\n以上。\n\n次の段落。"


def test_magic_words_and_empty_brackets_are_removed() -> None:
    text = w.clean_wikitext(
        "__NOTOC__\nノヴィ・サド（{{lang|sr|x}}）で（（{{a}}））1日([http://x.jp])、（笑）"
    )
    assert text == "ノヴィ・サドで1日、（笑）"


def test_to_article_has_licence_credit_url_and_date() -> None:
    article = w.to_article(page())
    assert article.id == "wikinews:42"
    assert article.published_on == date(2008, 1, 26)
    assert article.licence.code == "CC-BY-4.0" and article.licence.allow_adapt
    assert "Wikinews contributors" in article.author
    assert article.url.startswith("https://ja.wikinews.org/wiki/")
    assert "action=history" in article.asset_urls["history"]


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (page(ns="1"), "not_article_namespace"),
        (page(redirect=True), "redirect"),
        (page(text=WIKITEXT.replace("{{公開中}}", "{{査読中}}")), "not_published"),
        (
            page(text=WIKITEXT.replace("{{公開中}}", "").replace("{{自動アーカイブ済}}", "")),
            "no_publication_status",
        ),
        (page(text=WIKITEXT.replace("{{日付|2008年1月26日}}", "")), "no_date"),
        (page(text=WIKITEXT.replace("2008年1月26日", "2005年9月24日")), "before_licence_date"),
        (page(text="{{日付|2008年1月26日}}\n短い記事。\n{{公開中}}"), "stub"),
    ],
)
def test_skip_reasons(raw: w.RawPage, reason: str) -> None:
    with pytest.raises(w.SkipPage) as e:
        w.to_article(raw)
    assert e.value.reason == reason


def test_licence_date_boundary_is_inclusive() -> None:
    assert w.to_article(page(text=WIKITEXT.replace("2008年1月26日", "2005年9月25日")))


def write_dump(path: Path, pages: list[w.RawPage]) -> Path:
    """Write pages as a bz2 dump.

    Args:
        path: Output file.
        pages: Pages to include.

    Returns:
        The path.
    """
    from xml.sax.saxutils import escape

    ns = "http://www.mediawiki.org/xml/export-0.11/"
    body = "".join(
        f"<page><title>{escape(p.title)}</title><ns>{p.ns}</ns><id>{p.page_id}</id>"
        + ('<redirect title="x" />' if p.redirect else "")
        + f"<revision><id>{p.revision_id}</id><timestamp>{p.revised_at}</timestamp>"
        f'<text xml:space="preserve">{escape(p.text)}</text></revision></page>'
        for p in pages
    )
    path.write_bytes(bz2.compress(f'<mediawiki xmlns="{ns}">{body}</mediawiki>'.encode()))
    return path


def test_import_dump_and_reimport_is_unchanged(tmp_path: Path, conn: sqlite3.Connection) -> None:
    dump = write_dump(
        tmp_path / "d.xml.bz2",
        [page(), page(page_id="43", ns="4"), page(page_id="44", redirect=True)],
    )
    report = w.import_dump(conn, dump)
    assert report.imported == 1 and report.pages_seen == 3
    assert report.skipped == {"not_article_namespace": 1, "redirect": 1}
    assert db_articles.catalog_counts(conn, "wikinews") == {"unused": 1}
    assert db_articles.get_article(conn, "wikinews:42").published_on == date(2008, 1, 26)

    again = w.import_dump(conn, dump)
    assert again.imported == 0 and again.unchanged == 1


def test_database_can_be_read_during_a_large_import(
    settings: Settings, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    counts: list[int] = []

    def pages() -> Iterator[w.RawPage]:
        for i in range(400):  # over 4 MB, more than SQLite's page cache of 2 MB
            yield page(WIKITEXT + "あ" * 4000, page_id=str(i), title=f"t{i}")
        with closing(sqlite3.connect(settings.db_path, timeout=0)) as reader:
            counts.append(reader.execute("SELECT COUNT(*) FROM articles").fetchone()[0])

    monkeypatch.setattr(w, "iter_pages", lambda path: pages())
    report = w.import_dump(conn, Path("unused"))

    assert report.imported == 400
    assert counts == [0]


def test_reimport_keeps_catalog_status(tmp_path: Path, conn: sqlite3.Connection) -> None:
    dump = write_dump(tmp_path / "d.xml.bz2", [page()])
    w.import_dump(conn, dump)
    db_articles.update_catalog_item(conn, "wikinews:42", status="used")
    write_dump(tmp_path / "d.xml.bz2", [page(revision_id="1002")])
    report = w.import_dump(conn, dump)
    assert report.updated == 1
    assert db_articles.get_catalog_item(conn, "wikinews:42").status == "used"


def test_reimport_refreshes_text_when_the_cleaning_changed(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    dump = write_dump(tmp_path / "d.xml.bz2", [page()])
    w.import_dump(conn, dump)
    clean = db_articles.get_article(conn, "wikinews:42").text
    conn.execute("UPDATE articles SET text = '__NOTOC__' || text")  # as an older version left it
    report = w.import_dump(conn, dump)
    assert (report.updated, report.unchanged) == (1, 0)
    assert db_articles.get_article(conn, "wikinews:42").text == clean


def test_attribution_mentions_licence_and_adaptation() -> None:
    article = w.to_article(page())
    text = w.attribution(article, adapted=True)
    assert "CC BY 4.0" in text and article.url in text and "2008-01-26" in text
    assert "Adapted" in text
