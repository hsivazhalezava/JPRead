"""Compare the reading VOICEVOX uses with Sudachi's (docs/areas/speech.md)."""

from __future__ import annotations

import re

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
        if t.pos[0] in ("補助記号", "記号", "空白"):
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
