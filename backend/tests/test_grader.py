from __future__ import annotations

import shutil
from typing import Any

import pytest

from digest.config import REPO_ROOT, Settings
from digest.grading.common import WordDataMissing, common_words_path
from digest.grading.rules import GradeReport, grade_code, word_stats
from digest.grading.wordlist import WordList, _affixes, _headwords, _variants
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
    assert set(report.next_level_words) == {"住民", "目標"}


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


def test_reading_match_needs_shared_kanji() -> None:
    words = WordList.from_entries([("上る", "あがる", "N4"), ("割", "かつ", "N1")])
    assert words.level_of("上がる", reading="あがる") == "N4"
    assert words.level_of("勝つ", reading="かつ") is None
    assert words.level_of("あがる", reading="あがる") == "N4"


def test_kana_entry_matches_a_kanji_token_only_if_it_is_the_same_word() -> None:
    words = WordList.from_entries(
        [("どう", "どう", "N5"), ("銅", "どう", "N2"), ("できる", "できる", "N5")]
    )
    assert words.level_of("銅", reading="どう") == "N2"
    assert words.level_of("同", reading="どう") is None
    assert words.level_of("出来る", reading="できる") == "N5"


def test_variants() -> None:
    assert set(_variants("お・金持ち")) == {"お金持ち", "金持ち"}
    assert set(_variants("(お)茶")) == {"お茶", "茶"}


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
    # 39 of 46 content words is 84.8%, shown as 85%, which meets the threshold.
    draft = "町。" * 39 + "住民。" * 7
    report = grade_code(draft, draft + "あ" * 30, "N3", words, stretch_words=5)
    assert report.coverage < 0.85
    assert report.passed, report.problems
    # 38 of 45 is 84.4%, shown as 84%.
    draft = "町。" * 38 + "住民。" * 7
    report = grade_code(draft, draft + "あ" * 30, "N3", words, stretch_words=5)
    assert len(report.problems) == 1 and report.problems[0].startswith("Only 84%")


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
    words = WordList.from_entries([("会社", "かいしゃ", "N5")])
    words.suffixes = {"社": "N2", "回": "N5", "とき": "N5"}
    words.prefixes = {"同": "N2"}

    def levels(text: str) -> tuple[dict[str, dict[str, str]], set[str]]:
        stats = word_stats(text, words)
        return stats.words_by_level, set(stats.unlisted)

    assert levels("3回") == ({"N5": {"回": "回"}}, set())
    assert levels("赤十字社") == ({"N2": {"社": "社"}}, set())
    assert levels("社は") == ({}, {"社"})  # on its own it is another word
    assert levels("会社のとき")[1] == set()  # とき attaches to a phrase
    assert levels("同会社")[0] == {"N2": {"同": "同"}, "N5": {"会社": "会社"}}


def test_affixes_are_read_from_the_word_list() -> None:
    assert _affixes("～ころ; ～ごろ") == (["ころ", "ごろ"], [])
    assert _affixes("各～") == ([], ["各"])
    assert _affixes("いくら～ても") == ([], [])
    assert _affixes("こす (みずを～)") == ([], [])


@pytest.fixture
def no_common_words(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """JMdict is there, but has no common words.

    Args:
        settings: Test settings.
        monkeypatch: Pytest monkeypatch.
    """
    jmdict = common_words_path(settings.downloads_dir)
    jmdict.parent.mkdir(parents=True)
    jmdict.touch()
    monkeypatch.setattr("digest.grading.wordlist.load_common_words", lambda path: frozenset())


REPO_WORD_LIST = REPO_ROOT / "data" / "jlpt" / "jlpt_vocab.csv"


@pytest.mark.skipif(not REPO_WORD_LIST.exists(), reason="the JLPT list is not in Git")
@pytest.mark.usefixtures("no_common_words")
def test_jlpt_list_has_affix_levels(settings: Settings) -> None:
    settings.word_list_path.parent.mkdir()
    shutil.copy(REPO_WORD_LIST, settings.word_list_path)
    words = WordList.load(settings)
    stats = word_stats("16時に3回。3ヶ月。各選手。", words)
    assert stats.unlisted == {}
    assert set(stats.words_by_level["N5"]) == {"時", "回", "ヶ月"}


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


@pytest.mark.usefixtures("no_common_words")
def test_jlpt_list_is_read_from_the_data_directory(settings: Settings) -> None:
    with pytest.raises(WordDataMissing, match="README.md") as e:
        WordList.load(settings)
    assert str(settings.data_dir) in str(e.value)

    settings.word_list_path.parent.mkdir()
    settings.word_list_path.write_text("Original,Furigana,JLPT Level\n町,まち,N5\n", "utf-8")
    assert WordList.load(settings).level_of("町") == "N5"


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
    assert report.unlisted_words == ["サッカー", "震源"] and report.topic_words_used == ["野球"]


def test_hard_topic_words_are_left_out_of_the_unlisted_share(words: WordList) -> None:
    # 2 unlisted of 20 different words. 報道 (N1) is a topic word and does not count as a 21st.
    report = grade_unlisted("野球。サッカー。報道。", words, topic_words=["報道"])
    assert report.topic_words_used == ["報道"] and not report.offending_words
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
    assert brought_in.topic_words_used == []
    assert "Topic words not in the source, graded like other words: 抗議" in brought_in.warnings
    from_source = grade_code(
        draft, SOURCE_TEXT + "抗議が続いた。", "N3", words, stretch_words=5, topic_words=["抗議"]
    )
    assert from_source.passed and from_source.topic_words_used == ["抗議"]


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


def test_headwords_drop_usage_notes_and_affixes() -> None:
    assert _headwords("こす (みずを～)") == ["こす"]
    assert _headwords("(花を〜) 生ける, 活ける") == ["生ける", "活ける"]
    assert _headwords("～画") == []
    assert _headwords("(お)茶") == ["(お)茶"]


def test_pronouns_count_as_known_words(words: WordList) -> None:
    stats = word_stats("俺は本を読みました。", words)

    assert "俺" in stats.words_by_level["N5"]
    assert "俺" not in stats.unlisted
