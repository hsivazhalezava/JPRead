"""SudachiPy tokenisation with content-word filtering (docs/areas/level.md, steps 1-2)."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import takewhile

from sudachipy import Config, Dictionary, Morpheme, SplitMode, Tokenizer

from digest.grading.counters import counts_things

# Parts of speech that never count as content words.
IGNORED_POS = {"助詞", "助動詞", "補助記号", "記号", "空白", "接頭辞", "接尾辞"}
# Part of speech in English, by Sudachi's second level where it says more than the first.
_LABELS_BY_SECOND_LEVEL = {
    "固有名詞": "proper noun",
    "数詞": "number",
    "助動詞語幹": "auxiliary",  # そう and よう, which Sudachi files as noun and na-adjective
}
_LABELS = {
    "名詞": "noun",
    "代名詞": "pronoun",
    "動詞": "verb",
    "形容詞": "i-adjective",
    "形状詞": "na-adjective",
    "副詞": "adverb",
    "連体詞": "prenominal",
    "接続詞": "conjunction",
    "感動詞": "interjection",
    "助詞": "particle",
    "助動詞": "auxiliary",
    "接頭辞": "prefix",
    "接尾辞": "suffix",
}
_KATAKANA = re.compile(r"^[ァ-ヶー・]+$")
_LATIN_OR_DIGIT = re.compile(r"^[0-9０-９A-Za-zＡ-Ｚａ-ｚ.,%％\-ー]+$")


# Text blacked out on purpose in SCP works. Sudachi would take it for a word, together with the
# full stop before it.
_REDACTION = re.compile(r"(█+)")
# Hiragana in brackets after kanji: a reading, 真摯（しんし）, or a note, 彼（ら）.
_KANA_IN_BRACKETS = re.compile(r"(?<=[一-鿿々〆ヶ][（(])[ぁ-ゖー]+(?=[）)])")
_SYMBOL = ("補助記号", "一般")

# Sudachi's default plugins for the input, without IgnoreYomigana: that one joins up to 4 kana in
# brackets to the word before, also a note, so that 選手（アメリカ） was one word.
_INPUT_PLUGINS = [
    {"class": "com.worksap.nlp.sudachi.DefaultInputTextPlugin"},
    {
        "class": "com.worksap.nlp.sudachi.ProlongedSoundMarkPlugin",
        "prolongedSoundMarks": ["ー", "-", "⁓", "〜", "〰"],
        "replacementSymbol": "ー",
    },
]

_NAN_BEFORE = tuple("たちつてとだぢづでどなにぬねの")
_NAN_EXCEPTIONS = {"に": False, "じゃ": True, "ぞ": True}  # 何に, 何じゃ, 何ぞ
_NUMBER_START = tuple("十百千万億兆")


@dataclass(frozen=True)
class Token:
    surface: str
    dictionary_form: str
    normalized_form: str
    reading: str  # hiragana reading of the dictionary form when known, else of the surface
    pos: tuple[str, ...]
    parts: tuple[Token, ...] = ()  # Mode A units, used when a compound is not in the word list
    unknown: bool = False  # not in Sudachi's dictionary
    surface_reading: str = ""  # hiragana reading as written: いっ for 行っ

    @property
    def part_of_speech(self) -> str | None:
        """The kind of word, as the word card names it.

        Returns:
            The label, or None for punctuation, symbols and spaces.
        """
        if self.pos[0] == "助動詞" and self.normalized_form in ("だ", "です"):
            return "copula"
        return _LABELS_BY_SECOND_LEVEL.get(self.pos[1]) or _LABELS.get(self.pos[0])

    @property
    def is_unknown_katakana(self) -> bool:
        """Whether this is a katakana word Sudachi does not know, mostly a foreign name.

        Returns:
            True if it is.
        """
        return self.unknown and _KATAKANA.match(self.surface) is not None

    @property
    def is_content_word(self) -> bool:
        """Whether the token counts towards the level.

        Returns:
            False for function words, proper nouns, numbers, Latin text and unknown katakana
            words, which are mostly foreign names.
        """
        if not self.pos or self.pos[0] in IGNORED_POS:
            return False
        if self.pos[0] == "名詞" and self.pos[1] in ("固有名詞", "数詞"):
            return False
        if self.is_unknown_katakana:
            return False
        return not _LATIN_OR_DIGIT.match(self.surface)


def katakana_to_hiragana(text: str) -> str:
    """Convert katakana to hiragana.

    Args:
        text: Any text.

    Returns:
        The text with katakana replaced; other characters unchanged.
    """
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def shown_reading(word: str, reading: str) -> str:
    """The reading as lessons and word lists have it: a word in katakana keeps its katakana, any
    other gets hiragana.

    Args:
        word: Dictionary form.
        reading: Its reading, in either kana.

    Returns:
        The word itself if it is all katakana, else the reading in hiragana.
    """
    return word if _KATAKANA.match(word) else katakana_to_hiragana(reading)


@lru_cache(maxsize=1)
def _dictionary() -> Dictionary:
    return Dictionary(config=Config(system="core", inputTextPlugin=_INPUT_PLUGINS))


_per_thread = threading.local()


def _tokenizer() -> Tokenizer:
    """This thread's tokenizer. One cannot be used by two threads at once, and the server looks
    up words while a lesson is made. Making one is cheap: they share the dictionary."""
    if not hasattr(_per_thread, "tokenizer"):
        _per_thread.tokenizer = _dictionary().tokenizer(mode=SplitMode.C)
    return _per_thread.tokenizer


@lru_cache(maxsize=20000)
def lemma_reading(
    dictionary_form: str, surface_reading: str = "", conjugation: str = ""
) -> str | None:
    """Reading of a dictionary form, e.g. 引き上げる -> ひきあげる.

    Args:
        dictionary_form: Dictionary form of a word.
        surface_reading: Hiragana reading of the word as written. Tells 触れる read ふれる from
            触れる read さわれる.
        conjugation: Sudachi's conjugation type. Tells 来る read くる from 来る read きたる, where
            the reading of 来た (き) would mislead.

    Returns:
        The reading, or None if Sudachi does not have the word.
    """
    entries = [e for e in _dictionary().lookup(dictionary_form) if e.surface() == dictionary_form]
    same_type = [e for e in entries if e.part_of_speech()[4] == conjugation]
    readings = [katakana_to_hiragana(e.reading_form()) for e in same_type or entries]

    def shared_start(reading: str) -> int:
        pairs = zip(reading, surface_reading, strict=False)
        return sum(1 for _ in takewhile(lambda p: p[0] == p[1], pairs))

    return max(readings, key=shared_start, default=None)


@lru_cache(maxsize=20000)
def normalized_form(word: str) -> str:
    """Sudachi's normalized spelling of a word, e.g. できる -> 出来る.

    Args:
        word: A single word.

    Returns:
        The normalized form, or the word itself if Sudachi splits it.
    """
    morphemes = _tokenizer().tokenize(word)
    return morphemes[0].normalized_form() if len(morphemes) == 1 else word


def _make_token(m: Morpheme, parts: tuple[Token, ...] = ()) -> Token:
    surface = m.surface()
    form = m.dictionary_form()
    conjugation = m.part_of_speech()[4]
    reading = surface_reading = katakana_to_hiragana(m.reading_form())
    if form != surface:
        reading = lemma_reading(form, reading, conjugation) or reading
    # Sudachi takes 感じた for the old verb 感ずる. A text that has 感ずる itself keeps it.
    stem = form.removesuffix("ずる")
    if conjugation == "サ行変格" and stem != form and surface.startswith(f"{stem}じ"):
        form = f"{stem}じる"
        reading = f"{reading.removesuffix('ずる')}じる"
    return Token(
        surface=surface,
        dictionary_form=form,
        normalized_form=m.normalized_form(),
        reading=reading,
        pos=tuple(m.part_of_speech()),
        parts=parts,
        unknown=m.is_oov(),
        surface_reading=surface_reading,
    )


def _nani(after: Token | None) -> str:
    """Reading of 何 as a word of its own, which Sudachi always reads なん.

    Args:
        after: The next token.

    Returns:
        なん before a particle or auxiliary in た, だ or な (何の, 何です), with a few exceptions,
        and before a counter or number (何層, 何十人), else なに. A suffix keeps Sudachi's なん:
        何らか.
    """
    if after is None:
        return "なに"
    kind = after.pos[0]
    if kind in ("助詞", "助動詞"):
        by_sound = after.surface_reading.startswith(_NAN_BEFORE)
        nan = _NAN_EXCEPTIONS.get(after.surface, by_sound)
    elif kind == "名詞":
        nan = (
            after.surface.startswith(_NUMBER_START)
            or "助数詞可能" in after.pos
            or counts_things(after.surface)
        )
    else:
        nan = kind == "接尾辞"
    return "なん" if nan else "なに"


def _kana_in_brackets_as_symbols(text: str, tokens: list[Token]) -> list[Token]:
    """Make hiragana in brackets after kanji one symbol, so that it does not count as a word."""
    kana_at = {m.start(): m[0] for m in _KANA_IN_BRACKETS.finditer(text)}
    out = []
    position = 0
    kana_end = 0
    for token in tokens:
        if position in kana_at:
            kana = kana_at[position]
            kana_end = position + len(kana)
            out.append(Token(kana, kana, kana, kana, _SYMBOL, surface_reading=kana))
        elif position >= kana_end:
            out.append(token)
        position += len(token.surface)
    return out


def tokenize(text: str) -> list[Token]:
    """Tokenise in Sudachi mode C. A redaction (██) is a symbol, and so is hiragana in brackets
    after kanji: 真摯（しんし）.

    Args:
        text: Japanese text.

    Returns:
        Tokens, with mode A parts on compounds.
    """
    out = []
    for i, part in enumerate(_REDACTION.split(text)):
        if i % 2:
            out.append(Token(part, part, part, "", _SYMBOL))
        elif part:
            out += _tokenize(part)
    return out


def _tokenize(text: str) -> list[Token]:
    out = []
    for m in _tokenizer().tokenize(text):
        split = m.split(SplitMode.A)
        parts = tuple(_make_token(p) for p in split) if len(split) > 1 else ()
        out.append(_make_token(m, parts))
    for i, token in enumerate(out):
        # Sudachi tags 何 as a number where it counts (何か月), and なん is right there.
        if token.surface == "何" and token.pos[0] == "代名詞":
            reading = _nani(out[i + 1] if i + 1 < len(out) else None)
            out[i] = replace(token, reading=reading, surface_reading=reading)
    return _kana_in_brackets_as_symbols(text, out)
