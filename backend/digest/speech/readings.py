"""Compare the reading of VOICEVOX with Sudachi's, and correct it for 何 (docs/areas/speech.md)."""

from __future__ import annotations

import re
from collections import defaultdict

from digest.grading.tokeniser import Token, tokenize

_ROWS = {
    "ア": "アァカガサザタダナハバパマヤャラワヮ",
    "イ": "イィキギシジチヂニヒビピミリヰ",
    "ウ": "ウゥクグスズツヅヌフブプムユュルヴ",
    "エ": "エェケゲセゼテデネヘベペメレヱ",
    "オ": "オォコゴソゾトドノホボポモヨョロヲ",
}
_VOWEL = {kana: vowel for vowel, row in _ROWS.items() for kana in row}
_SAME_SOUND = str.maketrans("ヲヂヅヰヱ", "オジズイエ")
_ANY = "*"


def _katakana(text: str) -> str:
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in text)


def _normalise(reading: str) -> str:
    """One spelling per sound: コウコー and コオコオ are the same."""
    out: list[str] = []
    for ch in reading.translate(_SAME_SOUND):
        vowel = _VOWEL.get(out[-1]) if out else None
        if (ch == "ー" and vowel) or (ch, vowel) in (("ウ", "オ"), ("イ", "エ")):
            ch = vowel
        out.append(ch)
    return "".join(out)


def _expected(tokens: list[Token]) -> str:
    """Sudachi's reading, with _ANY for numbers, their counters and Latin text."""
    parts = []
    after_number = False
    for t in tokens:
        number = t.pos[1] == "数詞"
        counter = after_number and (t.pos[0] == "接尾辞" or "助数詞可能" in t.pos)
        after_number = number
        silent = t.pos[0] in ("補助記号", "記号", "空白")
        # The voice says hiragana in brackets, which the tokeniser makes a symbol.
        if silent and not re.fullmatch(r"[ぁ-ゖー]+", t.surface):
            continue
        reading = _katakana(t.surface_reading)
        if number or counter or not re.fullmatch(r"[ァ-ヺー]+", reading):
            parts.append(_ANY)
        elif t.pos[0] == "助詞" and t.surface in ("へ", "を"):
            parts.append("エ" if t.surface == "へ" else "オ")
        elif t.pos[0] in ("助詞", "接続詞", "感動詞") and t.surface.endswith("は"):
            parts.append(reading[:-1] + "ワ")
        else:
            parts.append(reading)
    return "".join(parts)


def nani_readings(sentence: str) -> list[tuple[str, str]]:
    """How each 何 of a sentence is read, for words that are only 何 (or 何に, in 何にも).

    Args:
        sentence: Japanese sentence.

    Returns:
        The katakana reading, and the first sound after it as the engine writes it: ("ナン", "デ")
        for 何です. The sound is empty at the end and before punctuation. A 何 before Latin text
        or digits is left out.
    """
    tokens = tokenize(sentence)
    out = []
    for i, token in enumerate(tokens):
        if token.surface not in ("何", "何に"):
            continue
        reading = _katakana(token.surface_reading)
        after = tokens[i + 1] if i + 1 < len(tokens) else None
        if len(reading) > 2:  # ナンニ
            sound = reading[2]
        elif after is None or after.pos[0] in ("補助記号", "記号", "空白"):
            sound = ""
        elif after.pos[0] == "助詞" and after.surface in ("は", "へ"):
            sound = {"は": "ワ", "へ": "エ"}[after.surface]
        else:
            sound = _katakana(after.surface_reading)[:1].translate(_SAME_SOUND)
            if not re.fullmatch(r"[ァ-ヺ]", sound):
                continue
        out.append((reading[:2], sound))
    return out


def correct_nani(kana: str, readings: list[tuple[str, str]]) -> str:
    """Correct how the engine says 何. It says ナニ almost everywhere, also in 何の and 何です.

    A user dictionary entry is no way to do it: with a priority high enough to work, 何の話 became
    ナンノバナシ.

    Args:
        kana: A sentence in the engine's accent notation: ナ'ニデ_スカ.
        readings: From nani_readings.

    Returns:
        The notation with ナニ or ナン as wanted. Left as it is where another word sounds the same,
        such as 難 in 難が, because the two cannot be told apart.
    """
    by_sound = defaultdict(list)
    for reading, sound in readings:
        by_sound[sound].append(reading)
    for sound, wanted in by_sound.items():
        after = rf"'?[/、]?_?{sound}" if sound else r"'?(?:$|[、？])"
        pattern = re.compile(rf"(?:^|(?<=[/、？]))(ナ'?)[ニン](?={after})")
        if len(pattern.findall(kana)) != len(wanted):
            continue
        last = iter([reading[1] for reading in wanted])
        kana = pattern.sub(lambda m, last=last: m[1] + next(last), kana)
    return kana


def same_reading(sentence: str, spoken: str) -> bool:
    """Whether the engine reads a sentence the way the furigana says.

    Numbers and Latin text are not compared: Sudachi reads them one character at a time.

    Args:
        sentence: Japanese sentence.
        spoken: Katakana reading of the engine.

    Returns:
        False if a word is read differently.
    """
    pattern = re.escape(_normalise(_expected(tokenize(sentence))))
    # The vowel after a skipped part may have been merged into it.
    pattern = re.sub(r"(?:\\\*)+[ウイ]", ".+.", pattern)
    pattern = re.sub(r"(?:\\\*)+", ".+", pattern)
    return re.fullmatch(pattern, _normalise(spoken)) is not None
