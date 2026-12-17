"""Find numbers in a draft that the source does not contain.

A plain comparison of values, part of the fact guardrail (docs/decisions.md D24). It cannot
tell whether a number is used for the right thing; the fidelity checker (the model) judges that.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal

from digest.grading.tokeniser import tokenize

_DIGITS = {c: i for i, c in enumerate("〇一二三四五六七八九")} | {"零": 0}
_SMALL_UNITS = {"十": 10, "百": 100, "千": 1000}
_BIG_UNITS = {"万": 10**4, "億": 10**8, "兆": 10**12}
_KANJI = "".join([*_DIGITS, *_SMALL_UNITS, *_BIG_UNITS])
_NUMBER = re.compile(rf"\d[\d,]*(?:\.\d+)?(?:[{_KANJI}]+(?:\d[\d,]*(?:\.\d+)?)?)*|[{_KANJI}]+")
# First year minus one.
_ERAS = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
_ERA_YEAR = re.compile(rf"({'|'.join(_ERAS)})(元|\d+|[{_KANJI}]+)年")
# Proportions: 1%, 5パーセント, 百分の一 (one hundredth), 3割 (30%).
_N = _NUMBER.pattern
_PROPORTION = re.compile(
    rf"(?P<percent>{_N})(?:%|パーセント)|(?P<whole>{_N})分の(?P<part>{_N})|(?P<tenths>{_N})割"
)
# Words for a half. Only on the source side: in a draft, a word is not checked as a number.
_HALF = re.compile(r"(?<!過)半(?:数|分)")
# 1/3 and 33% are the same proportion; a draft rounds.
PROPORTION_TOLERANCE = Decimal("0.005")


def parse_number(text: str) -> Decimal | None:
    """Value of a number in digits, kanji or a mix: 1万2000, 三百二十, 二〇〇九.

    Args:
        text: The number, NFKC normalised.

    Returns:
        The value, or None if it is not a number.
    """
    total = Decimal(0)
    group = Decimal(0)  # below the next 万, 億 or 兆
    pending: Decimal | None = None
    for part in re.findall(r"\d[\d,]*(?:\.\d+)?|[〇零一二三四五六七八九]+|.", text):
        if part[0].isdigit() and part[0].isascii():
            pending = Decimal(part.replace(",", ""))
        elif part[0] in _DIGITS:
            pending = Decimal("".join(str(_DIGITS[c]) for c in part))
        elif part in _SMALL_UNITS:
            group += (1 if pending is None else pending) * _SMALL_UNITS[part]
            pending = None
        elif part in _BIG_UNITS:
            group += pending or 0
            if not group:
                return None  # 万 on its own, as in 万博
            total += group * _BIG_UNITS[part]
            group, pending = Decimal(0), None
        else:
            return None
    return total + group + (pending or 0)


def _numbers(text: str) -> list[tuple[str, Decimal]]:
    """Every number-like span, including kanji inside words. Used on the source, where more
    known values only means fewer false alarms."""
    found = []
    for m in _NUMBER.finditer(text):
        value = parse_number(m[0])
        if value is not None:
            found.append((m[0], value))
    return found


def numerals(text: str) -> list[tuple[str, Decimal, int, int]]:
    """Numbers as Sudachi finds them: 一部, 千葉 or 八百屋 are words, 四月 and 五人 hold numbers.

    Args:
        text: Japanese text, NFKC normalised.

    Returns:
        Each number as written, with its value, start and end, in text order.
    """
    found: list[tuple[str, Decimal, int, int]] = []
    run: list[str] = []
    position = start = 0
    for token in [*tokenize(text), None]:
        if token is not None and token.pos[1] == "数詞":
            if not run:
                start = position
            run.append(token.surface)
        elif run:
            value = parse_number("".join(run))
            if value is not None:
                found.append(("".join(run), value, start, position))
            run = []
        if token is not None:
            position += len(token.surface)
    return found


def proportions(text: str) -> list[tuple[str, Decimal, int, int]]:
    """Proportions written with numbers: 1% and 百分の一 are both 0.01, 3割 is 0.3.

    Args:
        text: Japanese text, NFKC normalised.

    Returns:
        Each proportion as written, with its value as a fraction of 1, start and end.
    """
    found = []
    for m in _PROPORTION.finditer(text):
        if m["percent"]:
            numbers, scale = (m["percent"], Decimal(1)), Decimal(100)
        elif m["whole"]:
            numbers, scale = (m["part"], m["whole"]), Decimal(1)
        else:
            numbers, scale = (m["tenths"], Decimal(1)), Decimal(10)
        top, bottom = (n if isinstance(n, Decimal) else parse_number(n) for n in numbers)
        if top is not None and bottom:
            found.append((m[0], top / bottom / scale, m.start(), m.end()))
    return found


def _era_years(text: str) -> set[Decimal]:
    """Western years of the era years in a text."""
    years = set()
    for era, year in _ERA_YEAR.findall(text):
        value = Decimal(1) if year == "元" else parse_number(year)
        if value is not None:
            years.add(value + _ERAS[era])
    return years


def unsupported_numbers(draft: str, source: str, published_on: date | None) -> list[str]:
    """Numbers in the draft whose value is not in the source.

    The parts of the publication date are allowed, because the simplifier completes dates from
    it, and so are the month and year before it, for an event shortly before publication.
    So are Western years for era years and 15時 for 午後3時. Sudachi decides what is a
    number in the draft, so kanji inside a word (一部, 三菱) are not checked. A proportion is
    compared as a whole: 百分の一 matches 1%, 50% matches 半数, within PROPORTION_TOLERANCE.

    Args:
        draft: Adapted text.
        source: Original text.
        published_on: Publication date of the source.

    Returns:
        The numbers and proportions as written in the draft, without repeats.
    """
    draft = unicodedata.normalize("NFKC", draft)
    source = unicodedata.normalize("NFKC", source)
    known = {value for _, value in _numbers(source)} | _era_years(source)
    if published_on:
        year, month, day = published_on.year, published_on.month, published_on.day
        previous = (year, month - 1) if month > 1 else (year - 1, 12)
        known |= {Decimal(n) for n in (year, month, day, *previous)}
    hours = {
        parse_number(n) for n in re.findall(rf"(?:午後|夜|夕方)(\d+|[{_KANJI}]+)時", source)
    } - {None}
    known |= {h + 12 for h in hours}
    known |= {h - 12 for h in known if 12 < h < 24 and re.search(rf"{h}時", source)}

    ratios = [value for _, value, _, _ in proportions(source)]
    ratios += [Decimal("0.5") for _ in _HALF.finditer(source)]

    missing: list[str] = []
    covered: list[tuple[int, int]] = []
    for text, value, start, end in proportions(draft):
        covered.append((start, end))
        if not any(abs(value - r) <= PROPORTION_TOLERANCE for r in ratios):
            missing.append(text)
    for text, value, start, end in numerals(draft):
        inside = any(a <= start and end <= b for a, b in covered)
        if not inside and value not in known and text not in missing:
            missing.append(text)
    return list(dict.fromkeys(missing))
