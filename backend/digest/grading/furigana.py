"""Readings above the kanji of each token."""

from __future__ import annotations

import re
import unicodedata
from itertools import groupby

from digest.grading.numbers import parse_number
from digest.grading.rules import token_levels
from digest.grading.tokeniser import Token, katakana_to_hiragana, shown_reading, tokenize
from digest.grading.wordlist import WordList
from digest.models import LessonToken, RubySpan

_KANJI = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々〆ヶヵ]")
_HIRAGANA = re.compile(r"[ぁ-ゖー]+")
_ONES = ["", "いち", "に", "さん", "よん", "ご", "ろく", "なな", "はち", "きゅう"]
_HUNDREDS = {1: "ひゃく", 3: "さんびゃく", 6: "ろっぴゃく", 8: "はっぴゃく"}
_THOUSANDS = {1: "せん", 3: "さんぜん", 8: "はっせん"}
# Days of the month with their own reading, split into number and 日: ふつ + か.
_DAYS = {
    2: ("ふつ", "か"),
    3: ("みっ", "か"),
    4: ("よっ", "か"),
    5: ("いつ", "か"),
    6: ("むい", "か"),
    7: ("なの", "か"),
    8: ("よう", "か"),
    9: ("ここの", "か"),
    10: ("とお", "か"),
    14: ("じゅうよっ", "か"),
    20: ("はつ", "か"),
    24: ("にじゅうよっ", "か"),
}


def ruby(surface: str, reading: str) -> list[RubySpan]:
    """Put the reading above the kanji only: 見つかっ -> 見(み) つかっ.

    Args:
        surface: Word as written.
        reading: Its reading in hiragana.

    Returns:
        Spans that join up to the surface. One span over the whole word if the reading cannot
        be matched to the kana in it.
    """
    if not _KANJI.search(surface):
        return [RubySpan(text=surface)]
    if not _HIRAGANA.fullmatch(reading):  # Sudachi has no reading for the word
        return [RubySpan(text=surface)]
    runs = [
        (is_kanji, "".join(chars))
        for is_kanji, chars in groupby(surface, key=lambda c: bool(_KANJI.match(c)))
    ]
    pattern = "".join(
        "(.+?)" if is_kanji else re.escape(katakana_to_hiragana(run)) for is_kanji, run in runs
    )
    m = re.fullmatch(pattern, reading)
    if m is None:
        return [RubySpan(text=surface, reading=reading)]
    readings = iter(m.groups())
    return [
        RubySpan(text=run, reading=next(readings) if is_kanji else None) for is_kanji, run in runs
    ]


def number_reading(n: int) -> str | None:
    """Reading of a number when counting: 4 よん, 300 さんびゃく, 8000 はっせん.

    Args:
        n: The number.

    Returns:
        The reading in hiragana, or None outside 1 to 9999.
    """
    if not 0 < n < 10000:
        return None
    thousands, hundreds, tens, ones = n // 1000, n // 100 % 10, n // 10 % 10, n % 10
    out = []
    if thousands:
        out.append(_THOUSANDS.get(thousands, f"{_ONES[thousands]}せん"))
    if hundreds:
        out.append(_HUNDREDS.get(hundreds, f"{_ONES[hundreds]}ひゃく"))
    if tens:
        out.append("じゅう" if tens == 1 else f"{_ONES[tens]}じゅう")
    out.append(_ONES[ones])
    return "".join(out)


def _number(token: Token) -> int | None:
    if token.pos[1] != "数詞":
        return None
    value = parse_number(unicodedata.normalize("NFKC", token.surface))
    return int(value) if value is not None and value == int(value) else None


def _day(n: int, after_month: bool) -> tuple[str | None, str]:
    """Number and 日 readings of a day: 2 ふつ + か, 1 after a month つい + たち, 17 じゅうしち
    + にち."""
    if n == 1 and after_month:
        return "つい", "たち"
    if n in _DAYS:
        return _DAYS[n]
    reading = number_reading(n)
    if reading and n % 10 == 7:
        reading = reading.removesuffix("なな") + "しち"
    elif reading and n % 10 == 9:
        reading = reading.removesuffix("きゅう") + "く"
    return reading, "にち"


def _people(n: int) -> tuple[str | None, str]:
    """Number and 人 readings: 1 ひと + り, 2 ふた + り, 4 よ + にん."""
    if n in (1, 2):
        return ("ひと" if n == 1 else "ふた"), "り"
    reading = number_reading(n)
    if reading and n % 10 == 4:
        reading = reading.removesuffix("よん") + "よ"
    return reading, "にん"


def _counter_readings(tokens: list[Token]) -> dict[int, str]:
    """Readings of a number and the 日 or 人 after it, which Sudachi reads one by one.

    A kanji number always gets the reading for its counter (二日 ふつ + か). A number in digits
    gets one only where the counter changes it (3日 みっ + か), because digits are otherwise
    shown without furigana.

    Returns:
        Readings by token position.
    """
    out: dict[int, str] = {}
    for i in range(1, len(tokens)):
        n = _number(tokens[i - 1])
        if n is None or (i > 1 and tokens[i - 2].pos[1] == "数詞"):
            continue
        if tokens[i].surface == "日":
            number, counter = _day(n, after_month=i > 1 and tokens[i - 2].surface == "月")
        elif tokens[i].surface == "人":
            number, counter = _people(n)
        else:
            continue
        out[i] = counter
        digits = re.search(r"\d", tokens[i - 1].surface) is not None
        if number and (not digits or number != number_reading(n)):
            out[i - 1] = number
    return out


def annotate(sentence: str, words: WordList) -> list[LessonToken]:
    """Tokenise a sentence and add readings, levels and furigana.

    Args:
        sentence: Japanese sentence.
        words: Word list.

    Returns:
        Tokens whose surfaces join up to the sentence.
    """
    tokens = tokenize(sentence)
    levels = {id(token): level for token, level in token_levels(tokens, words)}
    fixed = _counter_readings(tokens)
    return [
        LessonToken(
            surface=t.surface,
            dictionary_form=t.dictionary_form,
            reading=shown_reading(t.dictionary_form, t.reading),
            level=levels.get(id(t)),
            is_content_word=t.is_content_word,
            part_of_speech=t.part_of_speech,
            ruby=[RubySpan(text=t.surface, reading=fixed.get(i))]
            # Sudachi reads digits one by one: 28億 would get にはちおく.
            if i in fixed or (t.pos[1] == "数詞" and re.search(r"\d", t.surface))
            else ruby(t.surface, t.surface_reading),
        )
        for i, t in enumerate(tokens)
    ]
