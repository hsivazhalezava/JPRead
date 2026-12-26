"""Words the learner knows: which words of a text they cover, and what the level check does."""

from __future__ import annotations

import pytest

from digest.grading.glossary import glossary_words
from digest.grading.known import KnownWords
from digest.grading.rules import MAX_TOPIC_WORDS, GradeReport, grade_code
from digest.grading.tokeniser import tokenize
from digest.grading.wordlist import WordList
from tests.conftest import EASY_SENTENCE, HARD_SENTENCE, SOURCE_TEXT, WORDS, text_of_ratio

HARD_WORDS = [("報道", "ほうどう"), ("抗議", "こうぎ"), ("達成", "たっせい")]


@pytest.mark.parametrize(
    ("known", "text", "covered"),
    [
        (("子供", "こども"), "子ども", True),
        (("子ども", "こども"), "子供", False),
        (("出来る", "できる"), "できる", True),
        (("できる", "できる"), "出来る", False),
        (("測る", "はかる"), "測る", True),
        (("測る", "はかる"), "計る", False),
        (("猫", "ねこ"), "ネコ", True),
        (("ネコ", "ネコ"), "ねこ", True),
        (("メダル", "メダル"), "メダル", True),
        (("種", "しゅ"), "種", True),
        (("種", "たね"), "種", False),  # Sudachi reads it しゅ
    ],
)
def test_what_a_known_word_covers(known: tuple[str, str], text: str, covered: bool) -> None:
    (token,) = tokenize(text)
    assert KnownWords([known]).covers(token) is covered


def grade(draft: str, words: WordList, *known: tuple[str, str], topic: tuple = ()) -> GradeReport:
    """Grade a draft for N3 that may have no hard word.

    Args:
        draft: Draft, which is its own source too.
        words: Word list.
        *known: Spelling and reading of the known words.
        topic: Topic words of the draft.

    Returns:
        The report.
    """
    return grade_code(
        draft,
        draft,
        "N3",
        words,
        stretch_words=5,
        max_unlisted_share=0.1,
        topic_words=list(topic),
        known=KnownWords(known),
    )


def test_a_draft_with_only_known_hard_words_passes_at_the_same_estimated_level(
    words: WordList,
) -> None:
    draft = EASY_SENTENCE + HARD_SENTENCE
    failed, passed = grade(draft, words), grade(draft, words, *HARD_WORDS)
    assert not failed.passed and failed.known_words == []
    assert passed.passed, passed.problems
    assert failed.estimated_level == passed.estimated_level == "N1"
    assert [(w.word, w.level) for w in passed.known_words] == [
        ("報道", "N1"),
        ("抗議", "N1"),
        ("達成", "N1"),
    ]
    assert {w.word for w in passed.words_above} == {"住民", "目標"}
    assert passed.coverage > failed.coverage


def test_a_known_word_without_a_level_counts_as_easy(words: WordList) -> None:
    draft = "会社の野球。"
    assert grade(draft, words).unlisted_words == ["野球"]
    report = grade(draft, words, ("野球", "やきゅう"))
    assert report.passed and report.unlisted_words == [] and report.unlisted_share == 0
    assert [(w.word, w.level) for w in report.known_words] == [("野球", None)]


def test_an_easy_known_word_is_not_reported(words: WordList) -> None:
    assert grade(EASY_SENTENCE, words, ("会社", "かいしゃ")).known_words == []


def test_the_kanji_of_known_words_give_no_warning() -> None:
    words = WordList.from_entries([("心理", "しんり", "N1")])
    [warning] = grade("心理。", words).warnings
    assert warning.startswith("Kanji two or more levels above N3")
    assert grade("心理。", words, ("心理", "しんり")).warnings == []


def test_a_known_topic_word_takes_no_place(words: WordList) -> None:
    draft = "報道の抗議の達成の野球。"
    topic = ("報道", "抗議", "達成", "野球")
    assert len(topic) == MAX_TOPIC_WORDS + 1
    assert set(grade(draft, words, topic=topic).topic_words_used) == {"報道", "抗議", "達成"}
    report = grade(draft, words, ("報道", "ほうどう"), topic=topic)
    assert set(report.topic_words_used) == {"抗議", "達成", "野球"}
    assert report.offending_words == [] and report.unlisted_words == []


def test_known_words_are_not_in_the_glossary() -> None:
    words = WordList.from_entries(WORDS)

    def glossary(target: str, *known: tuple[str, str], topic: tuple = ()) -> list[tuple]:
        text = "住民は報道を見て、野球とサッカーをした。"
        found = glossary_words(text, target, words, list(topic), 1, KnownWords(known))
        return [(w.word, w.level) for w in found]

    assert glossary("N3") == [("住民", "N2"), ("報道", "N1"), ("見る", None)]
    known = [("住民", "じゅうみん"), ("見る", "みる")]
    # The next word without a level takes the free place.
    assert glossary("N3", *known) == [("報道", "N1"), ("野球", None)]
    assert ("報道", "N1") not in glossary("N3", ("報道", "ほうどう"), topic=("報道",))
    assert ("報道", "N1") not in glossary("N1", ("報道", "ほうどう"))


def test_known_words_do_not_change_an_unrelated_draft(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "住民の目標。"
    assert grade(draft, words, *HARD_WORDS) == grade(draft, words)
