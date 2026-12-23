from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from digest.grading.numbers import malformed_numbers, parse_number, proportions, unsupported_numbers


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("320", 320),
        ("1,200", 1200),
        ("3.5", Decimal("3.5")),
        ("三百二十", 320),
        ("二〇〇九", 2009),
        ("1万2000", 12000),
        ("一万二千", 12000),
        ("3億5000万", 350_000_000),
        ("十", 10),
        ("万", None),
        ("二千〇七", 2007),
        ("二〇〇万", 2_000_000),
        ("二三十", 230),  # "twenty or thirty": only compared with the same spelling
        ("二〇〇十八", None),  # from a real draft: neither 2008 nor 2018
        ("二〇0七", None),
    ],
)
def test_parse_number(text: str, value: int | Decimal | None) -> None:
    assert parse_number(text) == value


SOURCE = "東京都は平成21年5月十六日午後3時、患者が1万2000人になったと発表した。"


def test_numbers_written_another_way_are_supported() -> None:
    draft = "2009年5月16日の15時、東京都は、患者が12000人になったと言った。"
    # Published in another year, so 2009 can only come from 平成21年.
    assert unsupported_numbers(draft, SOURCE, date(2011, 8, 2)) == []


@pytest.mark.parametrize(
    ("source", "draft", "unsupported"),
    [
        ("15時に始まる。", "午後3時に始まる。", []),
        ("十五時に始まる。", "午後3時に始まる。", []),
        ("十五時に始まる。", "午後四時に始まる。", ["四"]),
        ("15時間かかる。", "3時間かかる。", ["3"]),  # a length of time
    ],
)
def test_afternoon_hours_match_24_hour_times(
    source: str, draft: str, unsupported: list[str]
) -> None:
    assert unsupported_numbers(draft, source, None) == unsupported


def test_wrong_and_made_up_numbers_are_found() -> None:
    draft = "５月16日、患者は1万3000人になった。3人が入院した。"  # full-width 5 is fine
    assert unsupported_numbers(draft, SOURCE, None) == ["1万3000"]


def test_publication_date_and_the_month_before_are_allowed() -> None:
    draft = "2012年10月21日、駅に人が集まった。"
    assert unsupported_numbers(draft, "駅に人が集まった。", date(2012, 10, 21)) == []
    # Published on the 2nd about something on the 30th: the month and year before.
    assert unsupported_numbers("2011年12月30日に集まった。", "30日に", date(2012, 1, 2)) == []
    assert unsupported_numbers("2011年11月30日に集まった。", "30日に", date(2012, 1, 2)) == ["11"]


@pytest.mark.parametrize(
    ("source", "draft", "unsupported"),
    [
        ("昨年、開いた。", "2009年に開いた。", []),
        ("昨年、開いた。", "二〇〇九年に開いた。", []),
        ("昨年、開いた。", "2008年に開いた。", ["2008"]),  # the model worked it out wrong
        ("昨日、会見した。", "3月20日に会見した。", []),
        ("来月開く。", "4月に開く。", []),
        # The calculated number counts only as that part of a date.
        ("昨日、会見した。", "20人が会見した。", ["20"]),
        ("昨日、会見した。", "20日間会見した。", ["20"]),
        ("来月開く。", "4日に開く。", ["4"]),
        ("開いた。", "2009年に開いた。", ["2009"]),  # nothing in the source says so
    ],
)
def test_dates_of_relative_words_are_allowed_as_dates(
    source: str, draft: str, unsupported: list[str]
) -> None:
    assert unsupported_numbers(draft, source, date(2010, 3, 21)) == unsupported


def test_kanji_numerals_are_checked_but_kanji_inside_words_are_not() -> None:
    source = "警察は3月、5人を逮捕した。"
    assert unsupported_numbers("警察は四月、五人を逮捕した。", source, None) == ["四"]
    words = "一部の人が千葉の八百屋と三菱で一緒に働いた。万一のためだ。"
    assert unsupported_numbers(words, source, None) == []


def test_numbers_that_mix_two_ways_of_writing_are_malformed() -> None:
    # 二〇〇十八 used to be read as 2008, which the source has.
    source = "2008年に、二、三十人が来た。"
    assert malformed_numbers("二〇〇十八年に来た。二〇0八年だ。", source) == [
        "二〇〇十八",
        "二〇0八",
    ]
    fine = "二〇〇八年、2008年、二千八年、1万2000人、三百二十人、二三十人、2千人"
    assert malformed_numbers(fine, source) == []
    assert malformed_numbers("二〇〇十八年", "看板には二〇〇十八年とあった。") == []


def test_numbers_sudachi_takes_for_names_are_checked_as_numbers() -> None:
    draft = "月三千から六千キロほど売られた。"  # from a real draft: 月三 and 千 are "names"
    assert unsupported_numbers(draft, "月3000から6000キロ売った。", None) == []
    assert unsupported_numbers(draft, "月2000から6000キロ売った。", None) == ["三千"]


def test_proportions_as_fractions_of_one() -> None:
    found = [
        (text, float(value)) for text, value, _, _ in proportions("1%、5パーセント、百分の一、3割")
    ]
    assert found == [("1%", 0.01), ("5パーセント", 0.05), ("百分の一", 0.01), ("3割", 0.3)]


@pytest.mark.parametrize(
    ("source", "draft", "unsupported"),
    [
        ("全体の1%を使った。", "全体の百分の一を使った。", []),  # from a real run
        ("住民の約半数が反対した。", "住民の約50%が反対した。", []),
        ("3分の1が来た。", "33%が来た。", []),  # rounded
        ("3割が反対した。", "30%が反対した。", []),
        ("全体の1%を使った。", "全体の十分の一を使った。", ["十分の一"]),
        ("50人が来た。", "50%が来た。", ["50%"]),  # same number, not a proportion
        ("過半数が賛成した。", "50%が賛成した。", ["50%"]),  # more than half is not a half
    ],
)
def test_proportions_are_compared_as_amounts(
    source: str, draft: str, unsupported: list[str]
) -> None:
    assert unsupported_numbers(draft, source, None) == unsupported


def test_real_number_errors_are_still_found() -> None:
    # Three drafts from real runs (D24).
    assert unsupported_numbers("1万717人の患者", "1717人の患者", None) == ["1万717"]
    assert unsupported_numbers("二〇年五月から", "2000年5月から", None) == ["二〇"]
    assert unsupported_numbers("二〇〇一年一月に退職", "2007年1月に退職", None) == ["二〇〇一"]
