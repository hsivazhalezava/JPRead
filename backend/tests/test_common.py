from __future__ import annotations

import io

from digest.grading.common import parse_common_words
from digest.grading.wordlist import WordList

XML = """<JMdict>
<entry><k_ele><keb>会見</keb><ke_pri>nf01</ke_pri></k_ele>
  <r_ele><reb>かいけん</reb><re_pri>nf01</re_pri></r_ele></entry>
<entry><k_ele><keb>掲載</keb><ke_pri>nf06</ke_pri></k_ele></entry>
<entry><r_ele><reb>コメント</reb><re_pri>nf04</re_pri></r_ele></entry>
</JMdict>""".encode()


def test_top_bands_and_kana_readings() -> None:
    assert parse_common_words(io.BytesIO(XML)) == {"会見", "コメント"}


def test_common_words_cap_hard_levels_only() -> None:
    words = WordList.from_entries(
        [("会見", "かいけん", "N1"), ("町", "まち", "N5"), ("掲載", "けいさい", "N1")]
    )
    words.common = frozenset({"会見", "町", "新語"})
    assert words.level_of("会見") == "N3"
    assert words.level_of("町") == "N5"
    assert words.level_of("掲載") == "N1"
    assert words.level_of("新語") is None
