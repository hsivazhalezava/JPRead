from __future__ import annotations

import gzip
import io
import os
from pathlib import Path

import pytest

from digest.grading.common import (
    WordDataMissing,
    build_index,
    common_words,
    common_words_path,
    ensure_index,
    index_path,
    load_common_words,
    lookup_meanings,
)
from digest.grading.wordlist import WordList

XML = """<JMdict>
<entry><k_ele><keb>会見</keb><ke_pri>nf01</ke_pri></k_ele>
  <r_ele><reb>かいけん</reb><re_pri>nf01</re_pri></r_ele></entry>
<entry><k_ele><keb>掲載</keb><ke_pri>nf06</ke_pri></k_ele></entry>
<entry><r_ele><reb>コメント</reb><re_pri>nf04</re_pri></r_ele></entry>
</JMdict>""".encode()


def test_top_bands_and_kana_readings(tmp_path: Path) -> None:
    index = tmp_path / "jmdict.sqlite"
    build_index(io.BytesIO(XML), index, "test")
    assert common_words(index) == {"会見", "コメント"}


def test_index_is_built_once_and_again_when_the_download_changes(tmp_path: Path) -> None:
    download = common_words_path(tmp_path)
    download.parent.mkdir(parents=True)
    download.write_bytes(gzip.compress(XML))
    assert load_common_words(tmp_path) == {"会見", "コメント"}
    built = index_path(tmp_path).stat().st_mtime_ns

    ensure_index(tmp_path)
    assert index_path(tmp_path).stat().st_mtime_ns == built  # not rebuilt

    newer = XML.replace(b"nf06", b"nf02")  # 掲載 becomes common
    download.write_bytes(gzip.compress(newer))
    os.utime(download, ns=(built + 10**9, built + 10**9))
    assert load_common_words(tmp_path) == {"会見", "掲載", "コメント"}
    assert [p.name for p in download.parent.iterdir() if p.suffix == ".part"] == []


def test_without_a_download_common_words_fail_and_meanings_are_empty(tmp_path: Path) -> None:
    with pytest.raises(WordDataMissing, match="digest wordlist fetch"):
        load_common_words(tmp_path)
    assert lookup_meanings(tmp_path, {"会見": "かいけん"}) == {}


def test_common_words_cap_hard_levels_only() -> None:
    words = WordList.from_entries(
        [("会見", "かいけん", "N1"), ("町", "まち", "N5"), ("掲載", "けいさい", "N1")]
    )
    words.common = frozenset({"会見", "町", "新語"})
    assert words.level_of("会見") == "N3"
    assert words.level_of("町") == "N5"
    assert words.level_of("掲載") == "N1"
    assert words.level_of("新語") is None
