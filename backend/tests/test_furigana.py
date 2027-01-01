from __future__ import annotations

import pytest

from digest.grading.counters import number_reading
from digest.grading.furigana import annotate, ruby
from digest.grading.wordlist import WordList
from digest.models import LessonToken, RubySpan


def spans(surface: str, reading: str) -> list[tuple[str, str | None]]:
    return [(s.text, s.reading) for s in ruby(surface, reading)]


def test_reading_goes_over_the_kanji_only() -> None:
    assert spans("見つかっ", "みつかっ") == [("見", "み"), ("つかっ", None)]
    assert spans("取り寄せる", "とりよせる") == [
        ("取", "と"),
        ("り", None),
        ("寄", "よ"),
        ("せる", None),
    ]
    assert spans("高校生", "こうこうせい") == [("高校生", "こうこうせい")]


def test_words_without_kanji_or_reading_get_none() -> None:
    assert spans("インフルエンザ", "いんふるえんざ") == [("インフルエンザ", None)]
    assert ruby("髙", "髙") == [RubySpan(text="髙")]


def test_unmatched_reading_covers_the_whole_word() -> None:
    assert spans("見つかる", "はっけん") == [("見つかる", "はっけん")]


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("9月1日に来た。", [("9", "く"), ("1", "つい"), ("日", "たち")]),
        ("今月1日に来た。", [("今月", "こんげつ"), ("1", "つい"), ("日", "たち")]),
        ("毎月一日に来た。", [("毎月", "まいつき"), ("一", "つい"), ("日", "たち")]),
        ("月1日だけ来た。", [("日", "にち")]),
        ("1か月1日だけ来た。", [("1", "いっ"), ("日", "にち")]),
        ("16日に来た。", [("日", "にち")]),
        ("10月1日に来た。", [("1", "つい"), ("日", "たち")]),
        ("3日に来た。", [("3", "みっ"), ("日", "か")]),
        ("20日に来た。", [("20", "はつ"), ("日", "か")]),
        ("2人が来た。", [("2人", "ふたり")]),  # one word in Sudachi
        ("5人が来た。", [("人", "にん")]),
        ("4人が来た。", [("4", "よ"), ("人", "にん")]),
        # Kanji numbers always get the reading that goes with the counter.
        ("二日に来た。", [("二", "ふつ"), ("日", "か")]),
        ("八日に来た。", [("八", "よう"), ("日", "か")]),
        ("十四日に来た。", [("十四", "じゅうよっ"), ("日", "か")]),
        ("十七日に来た。", [("十七", "じゅうしち"), ("日", "にち")]),
        ("十九日に来た。", [("十九", "じゅうく"), ("日", "にち")]),
        ("四人が来た。", [("四", "よ"), ("人", "にん")]),
        ("十四人が来た。", [("十四", "じゅうよ"), ("人", "にん")]),
        ("三百人が来た。", [("三百", "さんびゃく"), ("人", "にん")]),
    ],
)
def test_days_and_people_after_a_number(sentence: str, expected: list) -> None:
    tokens = annotate(sentence, WordList.from_entries([]))
    found = [(s.text, s.reading) for t in tokens for s in t.ruby if s.reading]
    days = [f for f in found if f[0] not in ("月", "来")]
    assert days == expected


def test_numbers_with_digits_get_no_reading() -> None:
    tokens = annotate("赤字は28億8000万円で、二十三人だった。", WordList.from_entries([]))
    found = [(s.text, s.reading) for t in tokens for s in t.ruby if s.reading]
    assert not any(any(c.isdigit() for c in text) for text, _ in found)
    assert ("円", "えん") in found


def test_tokens_join_up_to_the_sentence() -> None:
    sentence = "１１月２６日午後１０時４７分ごろ、石川県で地震があった。"
    tokens = annotate(sentence, WordList.from_entries([("地震", "じしん", "N4")]))
    assert "".join(s.text for t in tokens for s in t.ruby) == sentence
    assert next(t.level for t in tokens if t.surface == "地震") == "N4"


@pytest.mark.parametrize(
    ("n", "reading"),
    [
        (4, "よん"),
        (19, "じゅうきゅう"),
        (300, "さんびゃく"),
        (608, "ろっぴゃくはち"),
        (3000, "さんぜん"),
        (8100, "はっせんひゃく"),
        (10000, "いちまん"),
    ],
)
def test_number_reading(n: int, reading: str | None) -> None:
    assert number_reading(n) == reading


def test_the_reading_of_a_word_in_katakana_stays_in_katakana() -> None:
    tokens = annotate("ユーロを使った。", WordList.from_entries([]))
    assert [(t.dictionary_form, t.reading) for t in tokens[:3]] == [
        ("ユーロ", "ユーロ"),
        ("を", "を"),
        ("使う", "つかう"),
    ]


def test_content_words_are_marked() -> None:
    words = WordList.from_entries([("魚", "さかな", "N5")])
    tokens = annotate("東京で魚と心理学。", words)
    content = [(t.surface, t.level) for t in tokens if t.is_content_word]
    assert content == [("魚", "N5"), ("心理学", None)]


def test_words_have_their_part_of_speech() -> None:
    tokens = annotate("魚を食べた。", WordList.from_entries([]))
    assert [t.part_of_speech for t in tokens] == ["noun", "particle", "verb", "auxiliary", None]


def forms_of(sentence: str) -> list[tuple[str, int, list[str]]]:
    """The tokens that start a word with forms: surface, number of endings, forms."""
    tokens = annotate(sentence, WordList.from_entries([]))
    return [(t.surface, t.endings, t.forms) for t in tokens if t.forms]


def test_the_first_token_of_a_word_has_its_forms() -> None:
    assert forms_of("急いで本を作られました。") == [
        ("急い", 1, ["te-form"]),
        ("作ら", 3, ["passive", "polite", "past"]),
    ]


def test_a_potential_verb_is_one_token_with_a_form() -> None:
    [verb] = [t for t in annotate("本が読める。", WordList.from_entries([])) if t.forms]
    assert (verb.dictionary_form, verb.endings, verb.forms) == ("読める", 0, ["potential"])
    assert verb.is_potential_verb


def test_a_word_with_an_ending_without_a_name_stays_split() -> None:
    assert forms_of("駅へ行こう。") == []
    assert forms_of("本をあげたかった。") == []


@pytest.mark.parametrize(
    ("sentence", "surface", "word", "reading", "part_of_speech"),
    [
        ("必要な本。", "必要", "必要", "ひつよう", "na-adjective"),
        ("本が必要だ。", "必要", "必要", "ひつよう", "noun"),
        ("学生ではない。", "で", "だ", "だ", "copula"),
        ("学生である。", "で", "である", "である", "copula"),
        ("学校で会う。", "で", "で", "で", "particle"),
    ],
)
def test_the_part_of_speech_is_that_of_the_whole_word(
    sentence: str, surface: str, word: str, reading: str, part_of_speech: str
) -> None:
    token = next(t for t in annotate(sentence, WordList.from_entries([])) if t.surface == surface)
    assert (token.dictionary_form, token.reading, token.part_of_speech) == (
        word,
        reading,
        part_of_speech,
    )


def test_forms_do_not_change_the_levels() -> None:
    words = WordList.from_entries([("作る", "つくる", "N5"), ("静か", "しずか", "N4")])
    tokens = annotate("静かに作られました。", words)
    assert [(t.surface, t.level, t.is_content_word) for t in tokens] == [
        ("静か", "N4", True),
        ("に", None, False),
        ("作ら", "N5", True),
        ("れ", None, False),
        ("まし", None, False),
        ("た", None, False),
        ("。", None, False),
    ]


def test_tokens_from_before_the_forms_still_load() -> None:
    old = annotate("本を読んだ。", WordList.from_entries([]))[2].model_dump()
    for name in ("forms", "endings", "is_potential_verb"):
        del old[name]
    token = LessonToken.model_validate(old)
    assert (token.forms, token.endings, token.is_potential_verb) == ([], 0, False)
