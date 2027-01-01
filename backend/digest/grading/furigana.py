"""Readings above the kanji of each token."""

from __future__ import annotations

import re
import unicodedata
from itertools import groupby

from digest.grading.counters import counter_reading, number_reading, word_reading
from digest.grading.forms import WordForms, word_forms
from digest.grading.numbers import parse_number
from digest.grading.rules import token_levels
from digest.grading.tokeniser import Token, katakana_to_hiragana, shown_reading, tokenize
from digest.grading.wordlist import WordList
from digest.models import LessonToken, RubySpan

_KANJI = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々〆ヶヵ]")
_HIRAGANA = re.compile(r"[ぁ-ゖー]+")
# Neighbouring digits, as in 二三日 (two or three days), which parse_number takes for 23. 一二 is
# left out: in the texts it is 12, as in 寛政一二年.
_DIGITS = "〇一二三四五六七八九"
_APPROXIMATE = re.compile(rf"(?<![{_DIGITS}])(?:二三|三四|四五|五六|六七|七八|八九)(?![{_DIGITS}])")
# Words for a month, after which 1日 is ついたち. A list, because 1か月1日 is not a date.
_MONTH_WORDS = frozenset(
    ["今月", "来月", "先月", "同月", "翌月", "前月", "当月", "本月", "毎月", "正月"]
)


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


def _number(token: Token) -> int | None:
    if token.pos[1] != "数詞":
        return None
    value = parse_number(unicodedata.normalize("NFKC", token.surface))
    return int(value) if value is not None and value == int(value) else None


def _is_month(token: Token | None) -> bool:
    """Whether a date can follow: 3月 and 今月, but not 月 read つき (月1日, one day a month)."""
    if token is None:
        return False
    return token.surface in _MONTH_WORDS or (token.surface, token.surface_reading) == ("月", "がつ")


def _is_other_side(token: Token) -> bool:
    """Whether a word after 対 is what the number is set against: 3対2, 一対多, 賛成52対反対48."""
    return token.pos[1] == "数詞" or token.surface in ("多", "少数", "反対")


def _counter_readings(tokens: list[Token]) -> dict[int, str]:
    """Readings of a number and the counter after it, which Sudachi reads one by one.

    A kanji number always gets the reading for its counter (二日 ふつ + か). A number in digits
    gets one only where the counter changes it (3日 みっ + か), because digits are otherwise
    shown without furigana.

    Returns:
        Readings by token position.
    """
    out: dict[int, str] = {}
    for i in range(1, len(tokens)):
        written, counter = tokens[i - 1].surface, tokens[i].surface
        before = tokens[i - 2] if i > 1 else None
        n = _number(tokens[i - 1])
        if n is None or (before and before.pos[1] == "数詞"):
            continue
        if _APPROXIMATE.search(written):
            continue
        if counter == "分" and tokens[i].surface_reading == "ぶん":  # a share: 三分の一
            continue
        if counter == "組" and before and before.surface == "年":  # a school class: 2年1組
            continue
        after = tokens[i + 1] if i + 1 < len(tokens) else None
        if counter == "対" and after and _is_other_side(after):  # but つい in 3対の羽
            out[i] = "たい"
            continue
        found = word_reading(written, counter) or counter_reading(
            n, counter, after_month=_is_month(before)
        )
        if found is None:
            continue
        number, out[i] = found
        if number is None:
            continue
        if "一千" in written:  # 一千 and 千 have the same value
            number = number.replace("せん", "いっせん", 1)
        digits = re.search(r"\d", written) is not None
        if not digits or number != number_reading(n):
            out[i - 1] = number
    return out


def _token_ruby(token: Token, fixed: str | None) -> list[RubySpan]:
    """Furigana of a token, with the reading from _counter_readings if it has one."""
    if token.pos[1] == "数詞" and re.search(r"\d", token.surface):
        # Sudachi reads digits one by one: 28億 would get にはちおく.
        return [RubySpan(text=token.surface, reading=fixed)]
    return ruby(token.surface, fixed or token.surface_reading)


def _with_forms(token: LessonToken, word: WordForms) -> LessonToken:
    """The first token of a word, with the forms of the whole word."""
    update = {
        "forms": list(word.forms),
        "endings": word.end - word.start - 1,
        "is_potential_verb": word.is_potential_verb,
        "part_of_speech": word.part_of_speech or token.part_of_speech,
    }
    if word.dictionary_form != token.dictionary_form:  # で in ではない and である
        update |= {"dictionary_form": word.dictionary_form, "reading": word.dictionary_form}
    return token.model_copy(update=update)


def annotate(sentence: str, words: WordList) -> list[LessonToken]:
    """Tokenise a sentence and add readings, levels, furigana and word forms.

    Args:
        sentence: Japanese sentence.
        words: Word list.

    Returns:
        Tokens whose surfaces join up to the sentence.
    """
    tokens = tokenize(sentence)
    levels = {id(token): level for token, level in token_levels(tokens, words)}
    fixed = _counter_readings(tokens)
    lesson_tokens = [
        LessonToken(
            surface=t.surface,
            dictionary_form=t.dictionary_form,
            reading=shown_reading(t.dictionary_form, t.reading),
            level=levels.get(id(t)),
            is_content_word=t.is_content_word,
            part_of_speech=t.part_of_speech,
            ruby=_token_ruby(t, fixed.get(i)),
        )
        for i, t in enumerate(tokens)
    ]
    for word in word_forms(tokens):
        if word.is_complete:
            lesson_tokens[word.start] = _with_forms(lesson_tokens[word.start], word)
    return lesson_tokens
