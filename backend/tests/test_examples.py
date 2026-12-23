"""Checks of the example sentences of grammar notes."""

from __future__ import annotations

import pytest

from digest.grading.examples import example_problem
from digest.grading.wordlist import WordList
from digest.models import GrammarExample
from tests.conftest import WORDS

LESSON = ["会社が電車を作る。"]


def problem(ja: str, phrase: str, pattern: str, *, en: str = "English.", target: str = "N3"):
    """Check one example against a one-sentence lesson.

    Args:
        ja: Example sentence.
        phrase: Phrase that shows the pattern.
        pattern: Pattern of the note.
        en: English of the example.
        target: Target level.

    Returns:
        The reason to drop it, or None.
    """
    words = WordList.from_entries([*WORDS, ("疑い", "うたがい", "N2")])
    return example_problem(
        GrammarExample(ja=ja, phrase=phrase, en=en), pattern, target, words, LESSON
    )


def test_an_example_in_easy_words_passes() -> None:
    assert problem("人が駅で話す。", "駅で", "〜で") is None


@pytest.mark.parametrize(
    ("ja", "phrase", "en", "reason"),
    [
        ("住民が駅で話す。", "駅で", "x", "住民 (N2)"),
        ("人が駅で話す。", "町で", "x", "phrase"),
        ("人が駅で話す。", "", "x", "phrase"),
        ("人が駅で話す。", "駅で", " ", "English"),
        ("会社が電車を作る。", "会社が", "x", "sentence of the lesson"),
        ("会社が電車を作る", "会社が", "x", "sentence of the lesson"),
        ("会社が電車を作る！", "会社が", "x", "sentence of the lesson"),
    ],
)
def test_reasons_to_drop_an_example(ja: str, phrase: str, en: str, reason: str) -> None:
    assert reason in problem(ja, phrase, "〜で", en=en)


def test_a_word_of_the_pattern_may_be_above_the_target() -> None:
    assert problem("人が乗る疑いがある。", "疑いがある", "〜疑いがある") is None
    # Not every word of the phrase, only those of the pattern.
    assert "疑い" in problem("疑いによると人が乗る。", "疑いによると", "〜によると")


def test_words_without_a_level_are_allowed() -> None:
    assert problem("人がサッカーを話す。", "人が", "〜が") is None


def test_the_target_level_decides() -> None:
    assert problem("住民が駅で話す。", "駅で", "〜で", target="N2") is None
