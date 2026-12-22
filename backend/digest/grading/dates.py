"""Dates of words that count from the publication date: 昨年, 来月, 昨日
(docs/areas/pipeline.md D24).

The lesson must not sound recent, so the simplifier replaces these words with dates. The dates
are worked out here: the prompts list them, and the fact guardrail accepts them.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

from digest.grading.tokeniser import tokenize

# Offset from the publication date. 今日 is left out because it also means "nowadays", and 先週
# and 来週 because they name no exact date. Words such as 前日 or 翌年 count from a date in the
# text, not from the publication date.
_YEARS = {"一昨年": -2, "おととし": -2, "昨年": -1, "去年": -1, "今年": 0, "本年": 0}
_YEARS |= {"来年": 1, "再来年": 2}
_MONTHS = {"先々月": -2, "先月": -1, "今月": 0, "来月": 1, "再来月": 2}
_DAYS = {"一昨日": -2, "おととい": -2, "昨日": -1, "昨夜": -1, "昨晩": -1, "今朝": 0, "本日": 0}
_DAYS |= {"明日": 1, "あす": 1, "明後日": 2, "あさって": 2}
# 来年度 is a fiscal year, which starts in April.
_RELATIVE = re.compile(rf"(?:{'|'.join([*_YEARS, *_MONTHS, *_DAYS])})(?!度)")


@dataclass(frozen=True)
class RelativeDate:
    """A word and its date. month and day are None where the word does not name them."""

    word: str
    year: int
    month: int | None = None
    day: int | None = None

    def __str__(self) -> str:
        parts = ((self.year, "年"), (self.month, "月"), (self.day, "日"))
        return f"{self.word} = " + "".join(f"{n}{unit}" for n, unit in parts if n is not None)


def _resolve(word: str, published_on: date) -> RelativeDate:
    if word in _YEARS:
        return RelativeDate(word, published_on.year + _YEARS[word])
    if word in _MONTHS:
        months = published_on.year * 12 + published_on.month - 1 + _MONTHS[word]
        return RelativeDate(word, months // 12, months % 12 + 1)
    day = published_on + timedelta(days=_DAYS[word])
    return RelativeDate(word, day.year, day.month, day.day)


def relative_dates(text: str, published_on: date | None) -> list[RelativeDate]:
    """Find the words that count from the publication date and work out their dates.

    Args:
        text: Source text.
        published_on: Publication date of the source.

    Returns:
        One entry per different word, in text order. Empty without a publication date. For
        example, 昨年 and 昨日 in a text of 1 March 2010 give 2009年 and 2010年2月28日.
    """
    if published_on is None:
        return []
    text = unicodedata.normalize("NFKC", text)
    if not _RELATIVE.search(text):
        return []
    starts = set()  # where a word can start: not inside another word, and not in a name (明日香)
    position = 0
    for token in tokenize(text):
        if token.pos[1] != "固有名詞":
            starts.add(position)
        position += len(token.surface)
    words = [m[0] for m in _RELATIVE.finditer(text) if m.start() in starts]
    return [_resolve(word, published_on) for word in dict.fromkeys(words)]


def date_notes(text: str, published_on: date | None) -> str:
    """The relative dates of a text as one line for a prompt.

    Args:
        text: Source text.
        published_on: Publication date of the source.

    Returns:
        For example "昨年 = 2009年, 昨日 = 2010年2月28日", or "none".
    """
    return ", ".join(map(str, relative_dates(text, published_on))) or "none"
