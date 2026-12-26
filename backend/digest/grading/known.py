"""Words the learner knows. They do not count as hard, whatever their level."""

from __future__ import annotations

from collections.abc import Iterable

from digest.grading.tokeniser import Token, katakana_to_hiragana, normalized_form, tokenize
from digest.grading.wordlist import kanji_in


class KnownWords:
    """The known words, looked up by spelling and reading.

    A word also covers another spelling with the same reading and normalized form, unless that
    spelling has a kanji the known one does not have: 子供 covers 子ども, but not the other way
    round. 測る does not cover 計る, although Sudachi normalizes both to 測る.
    """

    def __init__(self, words: Iterable[tuple[str, str]] = ()) -> None:
        # Normalized form and hiragana reading -> the kanji of each known spelling
        self._kanji: dict[tuple[str, str], list[set[str]]] = {}
        for word, reading in words:
            key = (normalized_form(word), katakana_to_hiragana(reading))
            self._kanji.setdefault(key, []).append(set(kanji_in(word)))

    def covers(self, token: Token) -> bool:
        """Whether the learner knows a word of a text.

        Args:
            token: The word.

        Returns:
            True if it is known.
        """
        if not self._kanji:
            return False
        key = (normalized_form(token.dictionary_form), katakana_to_hiragana(token.reading))
        kanji = set(kanji_in(token.dictionary_form))
        return any(kanji <= known for known in self._kanji.get(key, []))

    def covers_text(self, text: str) -> bool:
        """Whether the learner knows every word of a phrase, such as a topic word.

        Args:
            text: The phrase.

        Returns:
            True if it has content words and all are known.
        """
        content = [t for t in tokenize(text) if t.is_content_word]
        return bool(content) and all(self.covers(t) for t in content)


NONE_KNOWN = KnownWords()
