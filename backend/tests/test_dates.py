from __future__ import annotations

from datetime import date

import pytest

from digest.grading.dates import date_notes


@pytest.mark.parametrize(
    ("published_on", "text", "notes"),
    [
        (date(2010, 3, 21), "昨年、開いた。", "昨年 = 2009年"),
        (date(2010, 3, 21), "一昨年と再来年。", "一昨年 = 2008年, 再来年 = 2012年"),
        # Over the end of a month and of a year.
        (date(2010, 3, 1), "昨日、会見した。", "昨日 = 2010年2月28日"),
        (date(2012, 3, 1), "昨日、会見した。", "昨日 = 2012年2月29日"),
        (date(2010, 12, 31), "明日始まる。", "明日 = 2011年1月1日"),
        (date(2010, 1, 15), "先月から来月まで。", "先月 = 2009年12月, 来月 = 2010年2月"),
        (date(2010, 12, 15), "来月開く。", "来月 = 2011年1月"),
        # Attached to another word, and each word once.
        (date(2010, 3, 21), "昨年末と昨年12月。", "昨年 = 2009年"),
    ],
)
def test_words_that_count_from_the_publication_date(
    published_on: date, text: str, notes: str
) -> None:
    assert date_notes(text, published_on) == notes


@pytest.mark.parametrize(
    "text",
    [
        "来年度の予算。",  # a fiscal year: April 2010 for an article of March 2010
        "明日香村で見つかった。",  # a name
        "日本年金機構が発表した。",  # 本年 across two words
        "前日、翌年、先週。",  # no date of their own
        "今日では珍しい。",  # nowadays
    ],
)
def test_words_without_a_date_from_the_publication_date(text: str) -> None:
    assert date_notes(text, date(2010, 3, 21)) == "none"


def test_no_publication_date_gives_no_dates() -> None:
    assert date_notes("昨年、開いた。", None) == "none"
