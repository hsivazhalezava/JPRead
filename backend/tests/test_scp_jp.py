from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from digest import db, db_articles
from digest.sources import scp_jp
from digest.sources.archive import SkipPage

BODY = "「邪魔するぞ」と黒川は言った。部屋には誰もいなかった。\n" * 15

WIKITEXT = f"""[[include :scp-jp:theme:minimal]]
[[module CSS]]
#header {{ display: none; }}
[[/module]]
[[>]]
[[module Rate]]
[[/>]]
[[include :scp-jp:credit:start]]
**著者:** [[*user someone]]
[[include :scp-jp:credit:end]]
[!-- 編集メモ --]
{BODY}
[[include component:image-block
|name=a.jpg
|caption=図1
]]
"""


def page(**kw: Any) -> scp_jp.Page:
    """A page of an original Tale.

    Args:
        **kw: Overrides for Page fields.

    Returns:
        The page.
    """
    defaults = dict(
        url="https://scp-jp.wikidot.com/a-tale",
        page_name="a-tale",
        title="部屋",
        alternate_titles=[],
        tags=["jp", "tale"],
        created_by="poster",
        created_at="2020-12-19T16:54:33.000Z",
        attributions='[{"type": "SUBMITTER", "user": "poster"}]',
        lastmod="2021-01-01T00:00:00Z",
        raw_source=WIKITEXT,
    )
    return scp_jp.Page(**{**defaults, **kw})


def test_clean_removes_credits_styles_comments_and_images() -> None:
    assert scp_jp.clean_wikitext(WIKITEXT) == BODY.strip()


@pytest.mark.parametrize(
    ("wikitext", "plain"),
    [
        ("**説明:** //学名//と--取り消し--", "説明: 学名と取り消し"),
        ("[[[scp-173|彫刻]]]と[[[scp-682]]]", "彫刻とscp-682"),
        ("[https://example.com こちら]を[削除済]", "こちらを[削除済]"),
        ("あれは██だ[[footnote]]注記。[[/footnote]]。", "あれは██だ（注記。）。"),
        ('[[collapsible show="開く" hide="閉じる"]]\n中身\n[[/collapsible]]', "中身"),
        ("> ||~ 年齢||人数||\n> ||15||8||", "年齢 人数\n15 8"),
        ("> = **通達**\n> -----\n> ++ 見出し\n* 項目", "通達\n\n見出し\n項目"),
        ('[[div class="a"]]\n[[size 90%]]##gray|小声##[[/size]]\n[[/div]]', "小声"),
        ("> //始まり\n> 終わり//", "始まり\n終わり"),
        ("@@@@\n本文\n@@ @@", "本文"),
        (
            '[[span class="ruby"]]灯[[span class="rt"]]ひ[[/span]][[/span]]は詠う',
            "\\（灯|ひ\\）は詠う",
        ),
        (
            '[[span class="ruby"]][[[scp-1|地球]]][[span class="rt"]]あたま[[/span]][[/span]]だ',
            "\\（地球|あたま\\）だ",
        ),
        ('[[span class="ruby"]]彼[[span class="rt"]]・[[/span]][[/span]]だ', "彼だ"),
        ('[[span class="ruby"]]　空[[span class="rt"]]そら[[/span]][[/span]]', "\\（空|そら\\）"),
        (
            '[[span class="ruby"]][[span class="a"]]空[[/span]]'
            '[[span class="rt"]]そら[[/span]][[/span]]',
            "空\\（|そら\\）",
        ),
        ('終わり。\n[[div style="display: none;"]]\n反映用\n[[[scp-1|]]]\n[[/div]]', "終わり。"),
        ('[[div style="display:none"]]\n隠れた台詞\n[[/div]]', "隠れた台詞"),
        (
            "本文\n[[include :scp-jp:component:license-box\n|author=a]]\n"
            '[[div class="b"]]\n**ファイル名:** a.jpg\n[[/div]]\n'
            "[[include :scp-jp:component:license-box-end]]\n続き",
            "本文\n\n続き",
        ),
    ],
)
def test_clean_markup(wikitext: str, plain: str) -> None:
    assert scp_jp.clean_wikitext(wikitext) == plain


@pytest.mark.parametrize(
    "wikitext",
    [
        '[[module ListPages range="."]]\n%%content{2}%%\n[[/module]]',
        "[[html]]\n<p>a</p>\n[[/html]]",
        "[[tabview]]\n[[/tabview]]",
        "[[unknown-block]]本文[[/unknown-block]]",
    ],
)
def test_clean_skips_markup_it_cannot_turn_into_text(wikitext: str) -> None:
    with pytest.raises(SkipPage, match="unsupported_markup"):
        scp_jp.clean_wikitext(wikitext)


def test_to_article() -> None:
    article = scp_jp.to_article(page(title="SCP-1-JP", alternate_titles=["扉"]))

    assert article.id == "scp_jp:a-tale"
    assert article.title == "SCP-1-JP - 扉"
    assert article.author == "poster"
    assert article.published_on == date(2020, 12, 19)
    assert article.licence.code == "CC-BY-SA-3.0"
    assert article.licence.share_alike


def test_listed_authors_are_credited_instead_of_the_submitter() -> None:
    attributions = (
        '[{"type": "SUBMITTER", "user": "poster"}, {"type": "AUTHOR", "user": "a"},'
        ' {"type": "AUTHOR", "user": "b"}]'
    )

    assert scp_jp.to_article(page(attributions=attributions)).author == "a, b"


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"tags": ["tale"]}, "not_original_japanese"),
        ({"tags": ["jp", "hub"]}, "not_original_japanese"),
        ({"tags": ["jp", "tale", "アートワーク"]}, "artwork"),
        ({"tags": ["jp", "tale", "ジョーク"]}, "joke"),
        ({"page_name": "scp-1-jp-j"}, "joke"),
        ({"title": None}, "no_title"),
        ({"created_by": None, "attributions": None}, "no_author"),
        ({"raw_source": "短い。"}, "stub"),
        ({"raw_source": None}, "stub"),
    ],
)
def test_to_article_skips(fields: dict[str, Any], reason: str) -> None:
    with pytest.raises(SkipPage, match=reason):
        scp_jp.to_article(page(**fields))


@pytest.mark.parametrize("box", ["[[include :scp-jp:credit:cc4]]", "[[include credit:cc4]]"])
def test_a_page_released_under_4_0_is_credited_with_it(box: str) -> None:
    article = scp_jp.to_article(page(raw_source=box + WIKITEXT))
    assert article.licence.code == "CC-BY-SA-4.0"
    credit = scp_jp.attribution(article, adapted=False)
    assert "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)" in credit
    assert "3.0" not in credit


def test_content_warnings_of_the_wiki_become_content_tags() -> None:
    assert scp_jp.to_article(page()).content_tags == []
    tagged = scp_jp.to_article(page(tags=["jp", "scp", "性的", "アダルト"]))
    assert tagged.content_tags == ["sexual_content"]


def test_attribution_names_the_author_and_both_licences() -> None:
    article = scp_jp.to_article(page())
    plain, adapted = (scp_jp.attribution(article, adapted=a) for a in (False, True))
    assert "poster" in plain and article.url in plain and "CC BY-SA 3.0" in plain
    assert "4.0" not in plain and "CC BY-SA 4.0" in adapted and "Adapted" in adapted


def write_dataset(directory: Path, *pages: scp_jp.Page) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    rows = [p.model_dump() for p in pages]
    pq.write_table(pa.Table.from_pylist(rows), directory / "train-00000.parquet")


def test_import_dataset(tmp_path: Path) -> None:
    write_dataset(tmp_path / "data", page(), page(page_name="other", tags=["tale"]))
    conn = db.connect(tmp_path / "digest.sqlite")

    first = scp_jp.import_dataset(conn, tmp_path / "data")
    second = scp_jp.import_dataset(conn, tmp_path / "data")

    assert (first.pages_seen, first.imported) == (2, 1)
    assert first.skipped == {"not_original_japanese": 1}
    assert (second.imported, second.unchanged) == (0, 1)
    assert db_articles.catalog_counts(conn, "scp_jp") == {"unused": 1}
    assert db_articles.get_article(conn, "scp_jp:a-tale").text == BODY.strip()
    conn.close()


def test_a_new_import_updates_the_text_and_keeps_what_the_curator_found(
    tmp_path: Path, conn: sqlite3.Connection
) -> None:
    write_dataset(tmp_path / "data", page())
    scp_jp.import_dataset(conn, tmp_path / "data")
    db_articles.set_content_tags(conn, "scp_jp:a-tale", ["unreadable"])
    write_dataset(tmp_path / "data", page(raw_source=WIKITEXT + "追記。"))

    report = scp_jp.import_dataset(conn, tmp_path / "data")

    assert (report.imported, report.updated) == (0, 1)
    article = db_articles.get_article(conn, "scp_jp:a-tale")
    assert article.text.endswith("追記。")
    assert article.content_tags == ["unreadable"]


class FakeStream:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def __enter__(self) -> FakeStream:
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def raise_for_status(self) -> None:
        pass

    def iter_bytes(self, size: int) -> list[bytes]:
        return [self.content]


def test_ensure_dataset_downloads_once_and_checks_the_checksum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    urls: list[str] = []

    def stream(method: str, url: str, **kw: Any) -> FakeStream:
        urls.append(url)
        return FakeStream(b"abc")

    checksum = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    monkeypatch.setattr(httpx, "stream", stream)
    monkeypatch.setattr(scp_jp, "FILES", {"a.parquet": checksum})

    directory = scp_jp.ensure_dataset(tmp_path, "test")
    scp_jp.ensure_dataset(tmp_path, "test")

    assert (directory / "a.parquet").read_bytes() == b"abc"
    assert len(urls) == 1
    assert scp_jp.REVISION in urls[0]

    monkeypatch.setattr(scp_jp, "FILES", {"b.parquet": "0" * 64})
    with pytest.raises(ValueError, match="Checksum mismatch"):
        scp_jp.ensure_dataset(tmp_path, "test")
    assert not list(directory.glob("b.*"))
