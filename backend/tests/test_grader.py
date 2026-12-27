from __future__ import annotations

import gzip
from typing import Any

import pytest

from digest.config import Settings
from digest.grading.jmdict import WordDataMissing, jmdict_path
from digest.grading.rules import GradeReport, grade_code, word_stats
from digest.grading.wordlist import WordList
from digest.text import char_count
from tests.conftest import EASY_SENTENCE, HARD_SENTENCE, SOURCE_TEXT, text_of_ratio


def grade(text: str, words: WordList, target: str = "N3", **kw: Any) -> GradeReport:
    """Grade a draft against SOURCE_TEXT.

    Args:
        text: Draft.
        words: Word list.
        target: Target level.
        **kw: Passed to grade_code; stretch overrides stretch_words.

    Returns:
        The report.
    """
    return grade_code(text, SOURCE_TEXT, target, words, stretch_words=kw.pop("stretch", 5), **kw)


def test_easy_text_of_right_length_passes(words: WordList) -> None:
    report = grade(text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.78), words)
    assert report.passed, report.problems
    assert report.coverage == 1.0
    assert report.estimated_level == "N5"


def test_two_levels_above_fails_with_specific_words(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + HARD_SENTENCE
    report = grade(draft, words)
    assert not report.passed
    hard = {o.word for o in report.offending_words if o.reason == "two_or_more_above"}
    assert hard == {"報道", "抗議", "達成"}
    assert any("報道 (N1)" in p for p in report.problems)
    # 住民 and 目標 are N2: one level above N3, allowed as stretch words.
    assert {w.word for w in report.words_above if w.steps == 1} == {"住民", "目標"}


def test_too_many_next_level_words(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "住民の目標。"
    report = grade(draft, words, stretch=1)
    assert not report.passed
    assert any(o.reason == "next_level_over_limit" for o in report.offending_words)
    assert "Replace at least 1 of: 住民, 目標" in report.problems[0]


def test_length_outside_band_passes_with_a_note(words: WordList) -> None:
    short = grade(text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.4), words)
    assert short.passed and not short.length_ok and short.problems == []
    assert short.length_note.startswith("Too short")
    long = grade(text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 1.0), words)
    assert long.passed and long.length_note.startswith("Too long")


def test_length_feedback_is_in_characters(words: WordList) -> None:
    def problem(draft_chars: int) -> str:
        source = "あ" * 200  # N3: 140 to 170 characters
        draft = "町。" * (draft_chars // 2)
        return grade_code(draft, source, "N3", words, stretch_words=5).length_note

    assert "has 100 characters, but it must have 140 to 170. Add at least 40 " in problem(100)
    assert "has 200 characters, but it must have 140 to 170. Remove at least 30 " in problem(200)


def test_tolerance_of_five_points(words: WordList) -> None:
    # N3 band is 70-85%; 67% is inside the 5-point tolerance, 64% is outside.
    draft = EASY_SENTENCE * 10  # 180 characters
    for ratio, passes in ((0.67, True), (0.64, False), (0.89, True), (0.91, False)):
        source = "あ" * round(180 / ratio)
        report = grade_code(draft, source, "N3", words, stretch_words=5)
        assert report.length_ok is passes, (ratio, report.length_ratio)


def test_unlisted_words_are_reported_but_do_not_fail(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.75) + "ハリケーンが来た。"
    report = grade(draft, words)
    assert "ハリケーン" in report.unlisted_words
    assert report.passed


def test_proper_nouns_and_numbers_do_not_count(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "東京で3人。"
    assert not set(grade(draft, words).unlisted_words) & {"東京", "3"}


def test_a_level_applies_to_one_reading() -> None:
    words = WordList.from_entries(
        [
            ("種", "たね", "N3"),
            ("側", "そば", "N1"),
            ("そば", "そば", "N5"),
        ]
    )
    assert words.level_of("種", "たね") == "N3"
    assert words.level_of("種", "しゅ") is None
    assert words.level_of("側", "そば") == "N1"
    assert words.level_of("そば", "そば") == "N5"


def test_a_voiced_or_respelled_reading_is_the_same_word() -> None:
    words = WordList.from_entries(
        [
            ("箱", "はこ", "N5"),
            ("身近", "みぢか", "N3"),
            ("版", "はん", "N3"),
            ("版", "ばん", "N1"),
            ("或いは", "あるいは", "N2"),
        ]
    )
    assert words.level_of("箱", "ばこ") == "N5"
    assert words.level_of("身近", "みじか") == "N3"
    assert words.level_of("或いは", "あるいわ") == "N2"
    assert words.level_of("版", "ばん") == "N1"  # its own level
    assert words.level_of("ばこ", "ばこ") is None  # kana could be any word


def test_the_reading_of_a_conjugated_word_is_its_own() -> None:
    # Sudachi also has 過ぎる as よぎる, 強い as しい, 来る as きたる and 触れる as さわれる.
    words = WordList.from_entries(
        [
            ("過ぎる", "すぎる", "N4"),
            ("触れる", "ふれる", "N3"),
            ("強い", "つよい", "N5"),
            ("来る", "くる", "N5"),
        ]
    )
    stats = word_stats("時が過ぎた。強くなる。人が来た。手が触れた。", words)
    assert stats.words_by_level == {
        "N4": {"過ぎる": "過ぎ"},
        "N3": {"触れる": "触れ"},
        "N5": {"強い": "強く", "来る": "来"},
    }


def test_a_normalized_form_counts_with_its_own_reading() -> None:
    words = WordList.from_entries([("使う", "つかう", "N5")])
    assert words.level_of("使える", "つかえる", "使う") == "N5"


def test_another_spelling_needs_the_same_kanji() -> None:
    words = WordList.from_entries([("上る", "あがる", "N4"), ("本当", "ほんとう", "N5")])
    assert words.level_of("上がる", "あがる") == "N4"
    assert words.level_of("あがる", "あがる", "上がる") == "N4"
    assert words.level_of("本島", "ほんとう") is None


def test_kana_entry_matches_a_kanji_token_only_if_it_is_the_same_word() -> None:
    words = WordList.from_entries(
        [("どう", "どう", "N5"), ("銅", "どう", "N2"), ("できる", "できる", "N5")]
    )
    assert words.level_of("銅", "どう") == "N2"
    assert words.level_of("同", "どう") is None
    assert words.level_of("出来る", "できる") == "N5"


def test_a_kana_word_listed_only_in_kanji_takes_the_easiest() -> None:
    words = WordList.from_entries(
        [
            ("今", "いま", "N5"),
            ("居間", "いま", "N3"),
            ("雲", "くも", "N4"),
            ("すいか", "すいか", "N5"),
        ]
    )
    assert words.level_of("いま", "いま") == "N5"
    assert words.level_of("クモ", "くも", "蜘蛛") is None  # a spider, not a cloud
    assert words.level_of("スイカ", "すいか") == "N5"


def test_long_sentence_warns_without_failing(words: WordList) -> None:
    draft = EASY_SENTENCE.replace("。", "、") * 5 + "。"
    report = grade_code(draft, draft + "あ" * 20, "N3", words, stretch_words=5)
    assert report.passed, report.problems
    assert any(w.startswith("Long sentence") for w in report.warnings)


def test_kanji_warning_skips_topic_words() -> None:
    words = WordList.from_entries([("報道", "ほうどう", "N1"), ("道", "みち", "N5")])
    report = grade_code("報道。", "報道。", "N3", words, stretch_words=5)
    assert "Kanji two or more levels above N3: 報 (N1)" in report.warnings
    exempt = grade_code("報道。", "報道。", "N3", words, stretch_words=5, topic_words=["報道"])
    assert not exempt.warnings


def test_coverage_is_compared_as_the_shown_percentage(words: WordList) -> None:
    # 31 of 38 content words is 81.6%, shown as 82%, which meets the threshold.
    draft = "町。" * 31 + "住民。" * 7
    report = grade_code(draft, draft + "あ" * 30, "N3", words, stretch_words=5)
    assert report.coverage < 0.82
    assert report.passed, report.problems
    # 30 of 37 is 81.1%, shown as 81%.
    draft = "町。" * 30 + "住民。" * 7
    report = grade_code(draft, draft + "あ" * 30, "N3", words, stretch_words=5)
    assert len(report.problems) == 1 and report.problems[0].startswith("Only 81%")


def test_hard_words_are_allowed_up_to_the_limit(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + HARD_SENTENCE  # 3 hard words
    assert not [o for o in grade(draft, words, hard_words=3).offending_words]
    report = grade(draft, words, hard_words=2)
    assert len(report.offending_words) == 1
    assert any("at most 2 allowed. Replace at least 1 of" in p for p in report.problems)


def test_words_above_the_target_are_listed_also_within_the_limits(words: WordList) -> None:
    text = "住民が抗議を続けた。会社は目標を達成した。"
    report = grade_code(
        text, text, "N3", words, stretch_words=5, hard_words=3, topic_words=["抗議"]
    )
    assert report.offending_words == []
    assert [(w.word, w.level, w.steps, w.topic) for w in report.words_above] == [
        ("抗議", "N1", 2, True),
        ("達成", "N1", 2, False),
        ("住民", "N2", 1, False),
        ("目標", "N2", 1, False),
    ]


def test_affix_levels_apply_only_to_attached_words() -> None:
    words = WordList.from_entries(
        [
            ("会社", "かいしゃ", "N5"),
            ("～社", "～しゃ", "N2"),
            ("～回", "～かい", "N5"),
            ("～か月", "～かげつ", "N5"),
            ("～とき", "～とき", "N5"),
            ("同～", "どう～", "N2"),
        ]
    )

    def levels(text: str) -> tuple[dict[str, dict[str, str]], set[str]]:
        stats = word_stats(text, words)
        return stats.words_by_level, set(stats.unlisted)

    assert levels("3回") == ({"N5": {"回": "回"}}, set())
    assert levels("3ヶ月") == ({"N5": {"ヶ月": "ヶ月"}}, set())
    assert levels("赤十字社") == ({"N2": {"社": "社"}}, set())
    assert levels("社は") == ({}, {"社"})  # on its own it is another word
    assert levels("会社のとき")[1] == set()  # とき attaches to a phrase
    assert levels("同会社")[0] == {"N2": {"同": "同"}, "N5": {"会社": "会社"}}


# 18 different words from the test word list, all easy enough for N3.
EIGHTEEN_WORDS = (
    "会社。電車。駅。来年。町。人。作る。乗る。走る。話す。使う。考える。集まる。続く。"
    "新しい。速い。多い。静か。"
)


def grade_unlisted(unlisted: str, words: WordList, **kw: Any) -> GradeReport:
    """Grade 18 listed words plus some unlisted ones, with a 10% limit and the right length.

    Args:
        unlisted: Text with the unlisted words.
        words: Word list.
        **kw: Passed to grade_code.

    Returns:
        The report.
    """
    draft = EIGHTEEN_WORDS + unlisted
    source = draft + "あ" * round(char_count(draft) * 0.28)
    return grade_code(draft, source, "N3", words, stretch_words=5, max_unlisted_share=0.10, **kw)


def test_unlisted_words_are_counted_once(words: WordList) -> None:
    report = grade_unlisted("野球。サッカー。", words)  # 2 of 20 different words
    assert report.unlisted_share == 0.1 and report.passed, report.problems
    repeated = grade_unlisted("野球。サッカー。" + "野球。" * 20, words)
    assert repeated.unlisted_share == 0.1 and repeated.passed, repeated.problems
    # Repeating easy words does not make room for more unlisted ones.
    padded = grade_unlisted("野球。サッカー。震源。" + "町。" * 20, words)
    assert padded.unlisted_share == round(3 / 21, 4) and not padded.passed


def test_word_list_is_read_from_the_data_directory(settings: Settings) -> None:
    jmdict = jmdict_path(settings.downloads_dir)
    jmdict.parent.mkdir(parents=True)
    jmdict.write_bytes(gzip.compress(b"<JMdict/>"))
    with pytest.raises(WordDataMissing, match="README.md") as e:
        WordList.load(settings)
    assert str(settings.data_dir) in str(e.value)

    settings.word_list_path.parent.mkdir()
    settings.word_list_path.write_text("Original,Furigana,JLPT Level\n町,まち,N5\n", "utf-8")
    assert WordList.load(settings).level_of("町", "まち") == "N5"

    jmdict.write_bytes(b"<html>")
    with pytest.raises(gzip.BadGzipFile):  # before a run makes any LLM request
        WordList.load(settings)


def test_too_many_unlisted_words_fail_with_the_words(words: WordList) -> None:
    report = grade_unlisted("野球。サッカー。震源。", words)  # 3 of 21
    assert report.verdict == "too hard" and len(report.problems) == 1
    assert "14% of different words" in report.problems[0]
    assert "Replace at least 1 of" in report.problems[0]
    assert report.problems[0].endswith(": サッカー, 野球, 震源")
    # 5 of 23: two may stay (9%), three may not (13%).
    five = grade_unlisted("野球。サッカー。震源。王者。妊婦。", words)
    assert "Replace at least 3 of" in five.problems[0]


def test_unlisted_topic_words_are_not_counted(words: WordList) -> None:
    report = grade_unlisted("野球。サッカー。震源。", words, topic_words=["野球"])
    assert report.passed and report.unlisted_share == 0.1
    assert report.unlisted_words == ["サッカー", "震源"]


def test_hard_topic_words_are_left_out_of_the_unlisted_share(words: WordList) -> None:
    # 2 unlisted of 20 different words. 報道 (N1) is a topic word and does not count as a 21st.
    report = grade_unlisted("野球。サッカー。報道。", words, topic_words=["報道"])
    assert [w.word for w in report.words_above if w.topic] == ["報道"]
    assert not report.offending_words
    assert report.unlisted_share == 0.1


def test_topic_word_covers_the_words_it_is_made_of(words: WordList) -> None:
    draft = "町。" * 9 + "臨床心理学者の町。"  # Sudachi splits the word
    source = SOURCE_TEXT + "臨床心理学者の町。野球・サッカー。駅に人。"

    def graded(text: str, topic: list[str]) -> GradeReport:
        return grade_code(text, source, "N3", words, stretch_words=5, topic_words=topic)

    def unlisted(*topic: str) -> list[str]:
        return graded(draft, list(topic)).unlisted_words

    assert "臨床" in unlisted()
    assert unlisted("臨床心理学者") == []
    assert "臨床" in unlisted("臨床心理学者の町")  # a phrase, not a word
    company = graded(draft + "野球・サッカー。", ["臨床心理学者", "野球・サッカー"])
    assert company.unlisted_words == []
    assert "臨床" in unlisted("駅", "人", "町", "臨床心理学者")  # only three words count


def test_topic_word_the_source_does_not_use_is_graded_like_other_words(words: WordList) -> None:
    draft = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "抗議が続く。"  # 抗議 is N1
    brought_in = grade(draft, words, topic_words=["抗議"])
    assert not brought_in.passed and [w.word for w in brought_in.offending_words] == ["抗議"]
    assert not any(w.topic for w in brought_in.words_above)
    assert "Topic words not in the source, graded like other words: 抗議" in brought_in.warnings
    from_source = grade_code(
        draft, SOURCE_TEXT + "抗議が続いた。", "N3", words, stretch_words=5, topic_words=["抗議"]
    )
    assert from_source.passed
    assert [w.word for w in from_source.words_above if w.topic] == ["抗議"]


def test_short_source_keeps_its_length(words: WordList) -> None:
    source = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 1.0)
    n = char_count(source)
    shortened = text_of_ratio(EASY_SENTENCE, source, 0.78)

    def verdict(draft: str, limit: int) -> str:
        return grade_code(
            draft, source, "N3", words, stretch_words=5, full_length_chars=limit
        ).verdict

    assert verdict(source, n) == "passed"
    assert verdict(shortened, n) == "passed, length off target"
    # One character over the limit, the N3 band applies again.
    assert verdict(source, n - 1) == "passed, length off target"
    assert verdict(shortened, n - 1) == "passed"


def test_unknown_katakana_words_are_skipped(words: WordList) -> None:
    # イニエスタ is a name Sudachi does not know; サッカー is an ordinary word the list lacks.
    assert grade("イニエスタはサッカーの人。", words).unlisted_words == ["サッカー"]


def test_verdict_names_the_actual_problem(words: WordList) -> None:
    short = grade(EASY_SENTENCE, words)
    assert short.verdict == "passed, length off target"
    hard = grade(text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + HARD_SENTENCE, words)
    assert hard.verdict == "too hard"
    assert grade(HARD_SENTENCE, words).verdict == "too hard, length off target"
