"""JLPT word list: a CSV the owner supplies (data/jlpt/README.md, docs/areas/level.md D5). JLPT has
no official list, so levels are estimates ("about N3").
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from dataclasses import dataclass, field

from digest.config import Settings
from digest.grading.jmdict import WordDataMissing, ensure_index, require_jmdict
from digest.grading.levels import LEVEL_NUM
from digest.grading.tokeniser import lemma_reading, normalized_form


def kanji_in(text: str) -> list[str]:
    """Kanji (and 々) in a string, in order.

    Args:
        text: Any text.

    Returns:
        The characters.
    """
    return [ch for ch in text if "一" <= ch <= "鿿" or ch == "々"]


def require_word_data(settings: Settings) -> None:
    """Check that the word data a lesson needs exists, without reading it.

    Args:
        settings: Settings, for the paths.

    Raises:
        WordDataMissing: If JMdict or the JLPT word list is missing.
    """
    require_jmdict(settings.downloads_dir)
    if not settings.word_list_path.exists():
        raise WordDataMissing(
            f"{settings.word_list_path} is missing. See data/jlpt/README.md for its format."
        )


# First kana of a word without its voicing: 箱 is ばこ in ゴミ箱.
_UNVOICED = str.maketrans(
    "がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ",
    "かきくけこさしすせそたちつてとはひふへほはひふへほ",
)
# 身近 is みぢか or みじか, and Sudachi reads 或いは as あるいわ.
_SAME_SOUND = str.maketrans("ぢづは", "じずわ")


def _sound(reading: str) -> str:
    """A reading without what differs between two forms of one word."""
    return reading[:1].translate(_UNVOICED) + reading[1:].translate(_SAME_SOUND)


def _easiest(levels: Iterable[str]) -> str | None:
    return max(levels, key=LEVEL_NUM.__getitem__, default=None)


@dataclass
class WordList:
    """Levels by spelling and reading. 種 read たね and 種 read しゅ are two words."""

    levels: dict[tuple[str, str], str] = field(default_factory=dict)
    by_reading: dict[str, dict[str, str]] = field(default_factory=dict)  # spelling -> level
    by_sound: dict[tuple[str, str], str] = field(default_factory=dict)  # spelling and _sound
    by_kanji: dict[str, str] = field(default_factory=dict)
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

    def level_of(self, form: str, reading: str, normalized: str | None = None) -> str | None:
        """Level of a word.

        The spelling with its reading decides, also if the reading is only voiced (箱 read ばこ)
        or spelled in another way (身近 read みじか). Then Sudachi's normalized form with its own
        reading (使える is 使う). Otherwise the list may have the word in another spelling with
        the same reading: できる for 出来る, or 上る for 上がる. A word in kana that the list has
        only in kanji takes the easiest of them (いま is 今, not 居間), unless Sudachi knows
        which word it is: クモ is 蜘蛛, not 雲.

        Args:
            form: Dictionary form.
            reading: Its reading in hiragana.
            normalized: Its normalized form, if it is another one.

        Returns:
            The level, or None if unlisted.
        """
        normalized = normalized or form
        if level := self.levels.get((form, reading)):
            return level
        if kanji_in(form) and (level := self.by_sound.get((form, _sound(reading)))):
            return level
        if normalized != form:
            level = self.levels.get((normalized, lemma_reading(normalized, reading) or reading))
            if level:
                return level
        others = self.by_reading.get(reading, {})
        if not kanji_in(form):
            in_kana = [level for other, level in others.items() if not kanji_in(other)]
            if in_kana or not kanji_in(normalized):
                return _easiest(in_kana or others.values())
        kanji = kanji_in(form) or kanji_in(normalized)
        return _easiest(
            level
            for other, level in others.items()
            if kanji_in(other) == kanji or normalized_form(other) == normalized
        )

    def affix_level(self, *forms: str, after_word: bool, before_word: bool) -> str | None:
        """Level of a word the list only has as an affix, such as ～回 or 各～. The reading does
        not count, because it changes with the word: 三本 is さんぼん.

        Args:
            *forms: Written forms of the token.
            after_word: The token is attached to the word before it.
            before_word: The token is attached to the word after it.

        Returns:
            The level, or None if no affix matches in that position.
        """
        tables = [self.suffixes] * after_word + [self.prefixes] * before_word
        return _easiest(table[f] for table in tables for f in forms if f in table)

    @classmethod
    def from_entries(cls, entries: Iterable[tuple[str, str, str]]) -> WordList:
        """Build the lookup tables.

        Args:
            entries: (spelling, reading in hiragana, level) tuples. An affix has a ～ where the
                word goes.

        Returns:
            The word list.
        """
        out = cls()

        def keep[K](table: dict[K, str], key: K, level: str) -> None:
            table[key] = _easiest([level, table.get(key, level)]) or level

        for form, reading, level in entries:
            if "～" in form:
                affix = form.strip("～")
                # The normalized spelling covers variants: か月 also finds ヶ月 and カ月.
                for f in {affix, normalized_form(affix)}:
                    keep(out.suffixes if form.startswith("～") else out.prefixes, f, level)
                continue
            keep(out.levels, (form, reading), level)
            keep(out.by_sound, (form, _sound(reading)), level)
            keep(out.by_reading.setdefault(reading, {}), form, level)
            for k in kanji_in(form):
                keep(out.by_kanji, k, level)
        return out

    @classmethod
    def load(cls, settings: Settings) -> WordList:
        """Read the JLPT word list. Builds the JMdict index too if it is missing or old, so that a
        bad download fails here and not after the LLM requests of a run.

        Args:
            settings: Settings, for the paths.

        Returns:
            The word list.

        Raises:
            WordDataMissing: If JMdict or the JLPT word list is missing.
        """
        require_word_data(settings)
        ensure_index(settings.downloads_dir)
        with settings.word_list_path.open(encoding="utf-8", newline="") as f:
            return cls.from_entries(
                (row["Original"], row["Furigana"], row["JLPT Level"]) for row in csv.DictReader(f)
            )
