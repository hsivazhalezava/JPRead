"""Choose which words of a lesson go into the glossary (docs/areas/level.md)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from digest.grading.jmdict import lookup_meanings
from digest.grading.known import NONE_KNOWN, KnownWords
from digest.grading.levels import UNADAPTED_LEVEL, steps_above
from digest.grading.rules import (
    MAX_TOPIC_WORDS,
    token_levels,
    topic_forms,
    unknown_topic_words,
)
from digest.grading.tokeniser import shown_reading, tokenize
from digest.grading.wordlist import WordList

DictionarySource = Literal["jmdict", "jmdict_parts"]


@dataclass(frozen=True)
class GlossaryWord:
    word: str  # dictionary form
    reading: str
    level: str | None


def glossary_words(
    text: str,
    target: str,
    words: WordList,
    topic_words: list[str],
    max_unlisted: int,
    known: KnownWords = NONE_KNOWN,
) -> list[GlossaryWord]:
    """Topic words and words above the target level, then words without a level.

    N1 texts are not adapted and nothing is above N1, so there the N1 words are taken.

    Args:
        text: Lesson text.
        target: Target level.
        words: Word list.
        topic_words: Words the simplifier kept on purpose.
        max_unlisted: How many words without a level to include at most.
        known: Words the learner knows, which are left out.

    Returns:
        Words in the order they appear, each once.
    """
    topic = topic_forms(text, unknown_topic_words(topic_words, known)[:MAX_TOPIC_WORDS])
    lowest_step = 0 if target == UNADAPTED_LEVEL else 1
    found: dict[str, GlossaryWord] = {}
    unlisted = 0
    for token, level in token_levels(tokenize(text), words):
        lemma = token.dictionary_form
        if lemma in found or known.covers(token):
            continue
        if level is None and lemma not in topic and token.surface not in topic:
            unlisted += 1
            if unlisted > max_unlisted:
                continue
        elif level is not None and steps_above(level, target) < lowest_step:
            continue
        found[lemma] = GlossaryWord(lemma, shown_reading(lemma, token.reading), level)
    return list(found.values())


# Parts that carry no meaning of their own in a compound.
_NOT_A_PART = {"助詞", "助動詞", "補助記号", "記号", "空白"}


def word_parts(word: str) -> list[GlossaryWord]:
    """The smaller words a compound is made of: 容疑者 -> 容疑, 者.

    Args:
        word: Dictionary form of a word.

    Returns:
        The parts, without particles and symbols. Empty if Sudachi does not split the word.
    """
    tokens = tokenize(word)
    units = tokens[0].parts if len(tokens) == 1 else tokens
    return [
        GlossaryWord(t.dictionary_form, t.reading, None)
        for t in units
        if t.pos and t.pos[0] not in _NOT_A_PART
    ]


def meaning_from_parts(parts: list[GlossaryWord], meanings: dict[str, str]) -> str | None:
    """A meaning built from the first meaning of each part.

    Args:
        parts: Parts of a compound, from word_parts.
        meanings: Meanings by word, as from JMdict.

    Returns:
        For example "容疑 (suspicion) + 者 (person)", or None unless every part has a meaning:
        a compound explained by some of its parts would mislead.
    """
    if not parts or any(p.word not in meanings for p in parts):
        return None
    return " + ".join(f"{p.word} ({meanings[p.word].split('; ')[0]})" for p in parts)


def pick_meaning(
    word: str, parts: list[GlossaryWord], meanings: dict[str, str]
) -> tuple[str | None, DictionarySource | None]:
    """The word's own JMdict meaning, or one built from its parts.

    Args:
        word: Dictionary form.
        parts: Its parts, from word_parts.
        meanings: JMdict meanings of the word and its parts, where there are any.

    Returns:
        The meaning and where it came from. (None, None) if there is none.
    """
    if word in meanings:
        return meanings[word], "jmdict"
    from_parts = meaning_from_parts(parts, meanings)
    return (from_parts, "jmdict_parts") if from_parts else (None, None)


def dictionary_meaning(
    downloads_dir: Path, word: str, reading: str
) -> tuple[str | None, DictionarySource | None]:
    """JMdict meaning of one word, for words that are not in a lesson's glossary.

    Args:
        downloads_dir: Downloads directory.
        word: Dictionary form.
        reading: Its reading.

    Returns:
        The meaning and where it came from: the word itself, or its parts. (None, None) if
        there is none, or if JMdict has not been downloaded.
    """
    parts = word_parts(word)
    wanted = {p.word: p.reading for p in parts} | {word: reading}
    return pick_meaning(word, parts, lookup_meanings(downloads_dir, wanted))
