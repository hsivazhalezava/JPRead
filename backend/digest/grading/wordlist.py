"""JLPT word list by Robin Pourtaud (from Jonathan Waller's tanos.co.uk lists), CC BY-NC 4.0.

Not committed; data/jlpt/README.md says where to get it (docs/decisions.md D5). JLPT has no
official list, so levels are estimates ("about N3").
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field

from digest.config import Settings
from digest.grading.common import WordDataMissing, load_common_words, require_jmdict
from digest.grading.levels import LEVEL_NUM
from digest.grading.tokeniser import normalized_form

COMMON_LEVEL = "N3"


def kanji_in(text: str) -> set[str]:
    """Kanji (and 々) in a string.

    Args:
        text: Any text.

    Returns:
        The distinct characters.
    """
    return {ch for ch in text if "一" <= ch <= "鿿" or ch == "々"}


def require_word_data(settings: Settings) -> None:
    """Check that the files a word list is loaded from exist, without reading them.

    Args:
        settings: Settings, for the paths.

    Raises:
        WordDataMissing: If JMdict or the JLPT list has not been downloaded.
    """
    require_jmdict(settings.downloads_dir)
    if not settings.word_list_path.exists():
        raise WordDataMissing(
            f"{settings.word_list_path} is missing. See data/jlpt/README.md for where to get it."
        )


@dataclass
class WordList:
    """Easiest level per written form, plus (form, level) entries per reading."""

    by_form: dict[str, str]
    by_reading: dict[str, list[tuple[str, str]]]
    by_kanji: dict[str, str]
    common: frozenset[str] = frozenset()  # frequent in news, capped at COMMON_LEVEL
    suffixes: dict[str, str] = field(default_factory=dict)  # listed as ～回, ～側
    prefixes: dict[str, str] = field(default_factory=dict)  # listed as 各～, 同～

    def kanji_level(self, kanji: str) -> str | None:
        """Easiest level of any listed word written with this kanji.

        Args:
            kanji: A single kanji.

        Returns:
            The level, or None if no listed word uses it.
        """
        return self.by_kanji.get(kanji)

    def level_of(self, *forms: str, reading: str | None = None) -> str | None:
        """Easiest level among matching entries.

        A reading match counts when the token is written in kana, or when the entry's written
        form shares a kanji with the token (上がる matches 上る/あがる, but 勝つ does not match
        割/かつ). An entry listed only in kana matches a kanji token if it normalizes to one of
        the token's forms (できる matches 出来る, but どう does not match 銅).

        Args:
            *forms: Written forms of the token.
            reading: Hiragana reading.

        Returns:
            The level, or None if unlisted.
        """
        found = [self.by_form[f] for f in forms if f and f in self.by_form]
        if reading and reading in self.by_reading:
            token_kanji = set().union(*(kanji_in(f) for f in forms if f))
            for entry_form, level in self.by_reading[reading]:
                entry_kanji = kanji_in(entry_form)
                if entry_kanji:
                    same_word = not token_kanji or bool(token_kanji & entry_kanji)
                else:
                    same_word = not token_kanji or normalized_form(entry_form) in forms
                if same_word:
                    found.append(level)
        if not found:
            return None
        return self._capped(max(found, key=LEVEL_NUM.__getitem__), forms)  # easiest match wins

    def affix_level(self, *forms: str, after_word: bool, before_word: bool) -> str | None:
        """Level of a word the list only has as an affix, such as ～回 or 各～.

        Args:
            *forms: Written forms of the token.
            after_word: The token is attached to the word before it.
            before_word: The token is attached to the word after it.

        Returns:
            The level, or None if no affix matches in that position.
        """
        tables = [self.suffixes] * after_word + [self.prefixes] * before_word
        found = [table[f] for table in tables for f in forms if f in table]
        if not found:
            return None
        return self._capped(max(found, key=LEVEL_NUM.__getitem__), forms)

    def _capped(self, level: str, forms: tuple[str, ...]) -> str:
        if LEVEL_NUM[level] < LEVEL_NUM[COMMON_LEVEL] and self.common.intersection(forms):
            return COMMON_LEVEL
        return level

    @classmethod
    def from_entries(cls, entries: list[tuple[str, str, str]]) -> WordList:
        """Build the lookup tables.

        Args:
            entries: (written form, reading in hiragana, level) tuples.

        Returns:
            The word list, without common words.
        """
        by_form: dict[str, str] = {}
        by_reading: dict[str, list[tuple[str, str]]] = {}
        by_kanji: dict[str, str] = {}
        for form, reading, level in entries:
            forms = _variants(form)
            for k in kanji_in(form):
                if k not in by_kanji or LEVEL_NUM[level] > LEVEL_NUM[by_kanji[k]]:
                    by_kanji[k] = level
            for key in forms + _variants(reading):  # the kana spelling is a written form too
                if key not in by_form or LEVEL_NUM[level] > LEVEL_NUM[by_form[key]]:
                    by_form[key] = level
            for r in _variants(reading):
                for f in forms or [r]:
                    by_reading.setdefault(r, []).append((f, level))
        return cls(by_form=by_form, by_reading=by_reading, by_kanji=by_kanji)

    @classmethod
    def load(cls, settings: Settings) -> WordList:
        """Load the list and common words. Builds the JMdict index first if it is missing.

        Args:
            settings: Settings, for the paths.

        Returns:
            The word list.

        Raises:
            WordDataMissing: If JMdict or the JLPT list has not been downloaded.
        """
        require_word_data(settings)
        common = load_common_words(settings.downloads_dir)
        entries: list[tuple[str, str, str]] = []
        suffixes: dict[str, str] = {}
        prefixes: dict[str, str] = {}
        with settings.word_list_path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                level = row["JLPT Level"].strip()
                reading = next(iter(_headwords(row["Furigana"])), "")
                for form in _headwords(row["Original"]):
                    entries.append((form, reading, level))
                for table, forms in zip(
                    (suffixes, prefixes), _affixes(row["Original"]), strict=True
                ):
                    # The normalized spelling covers variants: か月 also finds ヶ月 and カ月.
                    for form in {*forms, *map(normalized_form, forms)}:
                        if form not in table or LEVEL_NUM[level] > LEVEL_NUM[table[form]]:
                            table[form] = level
        words = cls.from_entries(entries)
        words.suffixes, words.prefixes = suffixes, prefixes
        words.common = common
        return words


def _cell_parts(text: str) -> list[str]:
    """Entries in one CSV cell, without usage notes like こす (みずを～)."""
    text = re.sub(r"[(（][^)）]*[～〜][^)）]*[)）]|\s+[(（][^)）]*[)）]", "", text)
    return [p for part in re.split(r"[;,、]", text) if (p := part.strip())]


def _headwords(text: str) -> list[str]:
    """Words in one CSV cell. Affixes are left to _affixes."""
    return [p for p in _cell_parts(text) if not set(p) & set("～〜")]


def _affixes(text: str) -> tuple[list[str], list[str]]:
    """Suffixes (～回) and prefixes (各～) in one CSV cell, not patterns like いくら～ても."""
    parts = _cell_parts(text)
    suffixes = [m[1] for p in parts if (m := re.fullmatch(r"[～〜]([^～〜\s()（）]+)", p))]
    prefixes = [m[1] for p in parts if (m := re.fullmatch(r"([^～〜\s()（）]+)[～〜]", p))]
    return suffixes, prefixes


def _variants(text: str) -> list[str]:
    """Entries like 'お・金持ち' or '(お)茶' cover several spellings."""
    if not text:
        return []
    text = text.replace("（", "(").replace("）", ")")
    out = {text.replace("・", "").replace("(", "").replace(")", "")}
    if "・" in text:
        out.add(text.split("・", 1)[1])
    if "(" in text:
        out.add(re.sub(r"\([^)]*\)", "", text))
    return [v.strip() for v in out if v.strip()]
