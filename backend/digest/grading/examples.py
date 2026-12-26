"""Check the example sentences of grammar notes, which a model writes."""

from __future__ import annotations

from collections.abc import Sequence

from digest.grading.known import NONE_KNOWN, KnownWords
from digest.grading.levels import steps_above
from digest.grading.rules import token_levels
from digest.grading.tokeniser import Token, tokenize
from digest.grading.wordlist import WordList
from digest.models import GrammarExample


def _forms(token: Token) -> set[str]:
    return {token.surface, token.dictionary_form, token.normalized_form}


def _bare(sentence: str) -> str:
    return sentence.strip().rstrip("。！？!?")


def example_problem(
    example: GrammarExample,
    pattern: str,
    target: str,
    words: WordList,
    sentences: Sequence[str],
    known: KnownWords = NONE_KNOWN,
) -> str | None:
    """Why an example cannot be shown.

    Words of the pattern itself may be above the target: 疑い is, and 〜疑いがある has no example
    without it. Words without a JLPT level are allowed, as in the lesson (D17).

    Args:
        example: The example.
        pattern: Grammar pattern of its note.
        target: Target level.
        words: Word list.
        sentences: Sentences of the lesson.
        known: Words the learner knows, which are allowed.

    Returns:
        The reason, or None if the example is fine.
    """
    if not example.phrase or example.phrase not in example.ja:
        return "its phrase is not in it"
    if not example.en.strip():
        return "it has no English"
    if _bare(example.ja) in {_bare(s) for s in sentences}:
        return "it is a sentence of the lesson"
    in_pattern = {form for token in tokenize(pattern) for form in _forms(token)}
    hard = [
        f"{token.surface} ({level})"
        for token, level in token_levels(tokenize(example.ja), words)
        if level
        and steps_above(level, target) > 0
        and not _forms(token) & in_pattern
        and not known.covers(token)
    ]
    return f"too hard: {', '.join(hard)}" if hard else None
