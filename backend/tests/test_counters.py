from __future__ import annotations

import pytest

from digest.grading.counters import counter_reading, number_reading
from digest.grading.furigana import annotate
from digest.grading.rules import token_levels
from digest.grading.tokeniser import tokenize
from digest.grading.wordlist import WordList

PLACES = (1, 3, 4, 6, 7, 8, 9, 10, 100, 1000, 10000)


def said(n: int, counter: str) -> str:
    found = counter_reading(n, counter)
    assert found is not None
    return "".join(part or "" for part in found)


def shown(sentence: str) -> str:
    """The sentence with its furigana in brackets."""
    tokens = annotate(sentence, WordList.from_entries([]))
    return "".join(
        f"{s.text}[{s.reading}]" if s.reading else s.text for t in tokens for s in t.ruby
    )


@pytest.mark.parametrize(
    ("counter", "expected"),
    [
        # k, s, t and h change the number. h changes itself too.
        (
            "回",
            "いっかい さんかい よんかい ろっかい ななかい はっかい "
            "きゅうかい じゅっかい ひゃっかい せんかい いちまんかい",
        ),
        (
            "冊",
            "いっさつ さんさつ よんさつ ろくさつ ななさつ はっさつ "
            "きゅうさつ じゅっさつ ひゃくさつ せんさつ いちまんさつ",
        ),
        (
            "頭",
            "いっとう さんとう よんとう ろくとう ななとう はっとう "
            "きゅうとう じゅっとう ひゃくとう せんとう いちまんとう",
        ),
        (
            "発",
            "いっぱつ さんぱつ よんはつ ろっぱつ ななはつ はっぱつ "
            "きゅうはつ じゅっぱつ ひゃっぱつ せんぱつ いちまんぱつ",
        ),
        # Other sounds change nothing.
        (
            "枚",
            "いちまい さんまい よんまい ろくまい ななまい はちまい "
            "きゅうまい じゅうまい ひゃくまい せんまい いちまんまい",
        ),
        # Voiced after ん
        (
            "本",
            "いっぽん さんぼん よんほん ろっぽん ななほん はっぽん "
            "きゅうほん じゅっぽん ひゃっぽん せんぼん いちまんぼん",
        ),
    ],
)
def test_the_sound_of_the_counter_and_the_end_of_the_number_decide(
    counter: str, expected: str
) -> None:
    assert [said(n, counter) for n in PLACES] == expected.split()


@pytest.mark.parametrize(
    ("n", "counter", "expected"),
    [
        # Only the end of the number counts.
        (21, "本", "にじゅういっぽん"),
        (30, "分", "さんじゅっぷん"),
        (300, "本", "さんびゃっぽん"),
        (100000000, "本", "いちおくほん"),
        (15000000, "円", "せんごひゃくまんえん"),
        # Voiced
        (3, "階", "さんがい"),
        (8, "階", "はっかい"),
        (3, "軒", "さんげん"),
        (1000, "匹", "せんびき"),
        (3, "足", "さんぞく"),
        (3, "票", "さんびょう"),
        (3, "杯", "さんばい"),
        (3, "編", "さんぺん"),
        # p after 4 too
        (4, "分", "よんぷん"),
        (4, "分間", "よんぷんかん"),
        (4, "泊", "よんぱく"),
        (4, "敗", "よんぱい"),
        # Another reading of the last digit
        (4, "時", "よじ"),
        (7, "時", "しちじ"),
        (9, "時", "くじ"),
        (4, "時半", "よじはん"),
        (7, "時半", "しちじはん"),
        (7, "時間", "しちじかん"),
        (19, "時", "じゅうくじ"),
        (4, "月", "しがつ"),
        (7, "月", "しちがつ"),
        (9, "月", "くがつ"),
        (2004, "年", "にせんよねん"),
        (2007, "年", "にせんななねん"),
        (2009, "年", "にせんきゅうねん"),
        (4, "年度", "よねんど"),
        (7, "年間", "ななねんかん"),
        (9, "年生", "きゅうねんせい"),
        (14, "円", "じゅうよえん"),
        (4, "畳", "よじょう"),
        # ひと and ふた, only for 1 and 2 themselves
        (1, "箱", "ひとはこ"),
        (2, "袋", "ふたふくろ"),
        (3, "皿", "さんさら"),
        (21, "株", "にじゅういっかぶ"),
        (3, "袋", "さんふくろ"),
        (10, "袋", "じゅっぷくろ"),
        (4, "箱", "よんはこ"),
        (4, "切れ", "よんきれ"),
        (8, "切れ", "はちきれ"),
        (1, "柱", "ひとはしら"),
        (3, "柱", "みはしら"),
        (8, "柱", "やはしら"),
        (72, "柱", "ななじゅうにはしら"),
        (108, "柱", "ひゃくはちはしら"),
        (1, "部屋", "ひとへや"),
        (3, "部屋", "さんへや"),
        (6, "部屋", "ろくへや"),
        (10, "部屋", "じゅっへや"),
        (1, "カップ", "いちかっぷ"),
        (8, "カップ", "はちかっぷ"),
        (10, "カップ", "じゅっかっぷ"),
        # The general rule
        (1, "層", "いっそう"),
        (1, "班", "いっぱん"),
        (1, "列", "いちれつ"),
        (10, "列", "じゅうれつ"),
        (1, "例", "いちれい"),
        (1, "対", "いっつい"),
        (8, "対", "はっつい"),
        # Ones that differ from ichiran
        (3, "羽", "さんわ"),
        (10, "羽", "じゅうわ"),
        (6, "粒", "ろくつぶ"),
        (10, "章", "じゅっしょう"),
        (7, "条", "ななじょう"),
        (7, "段", "ななだん"),
        (7, "畳", "ななじょう"),
        # Whole words and days
        (20, "歳", "はたち"),
        (17, "日間", "じゅうしちにちかん"),
        (20, "日間", "はつかかん"),
        (1, "日間", "いちにちかん"),
        (0, "本", "ほん"),
    ],
)
def test_exceptions(n: int, counter: str, expected: str) -> None:
    assert said(n, counter) == expected


@pytest.mark.parametrize("spelling", ["か月", "カ月", "ヶ月", "ヵ月", "ケ月", "箇月"])
def test_spellings_of_ka_are_one_counter(spelling: str) -> None:
    assert said(6, spelling) == "ろっかげつ"


def test_other_words_have_no_rules() -> None:
    assert counter_reading(2, "世代") is None
    assert counter_reading(3, "魚") is None


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("三本ある。", None),  # a name in Sudachi, not covered
        ("ペンは三本ある。", "三[さん]本[ぼん]"),
        ("一匹いた。", "一[いっ]匹[ぴき]"),
        ("一千人が来た。", "一千[いっせん]人[にん]"),
        ("三か月続いた。", "三[さん]か月[げつ]"),
        # Digits get a reading only where the counter changes it.
        ("水を1本買った。", "1[いっ]本[ぽん]"),
        ("水を3本買った。", "3本[ぼん]"),
        ("水を2本買った。", "2本[ほん]"),
        ("30分待った。", "30[さんじゅっ]分[ぷん]"),
        ("1500万円だ。", "1500万円[えん]"),
        ("7月に行く。", "7[しち]月[がつ]"),
        ("１０分待った。", "１０[じゅっ]分[ぷん]"),
        ("寛政一二年のことだ。", "一二[じゅうに]年[ねん]"),
        ("背中に一対の翼がある。", "一[いっ]対[つい]"),
        ("3対の足がある。", "3対[つい]"),
        ("3対2で勝った。", "3対[たい]2"),
        ("一対一で勝った。", "一[いち]対[たい]一[いち]"),
        ("一対多で勝つ。", "対[たい]多"),
        ("賛成52対反対48だ。", "52対[たい]"),
        # Left alone
        ("三分の一になった。", "分[ぶん]"),
        ("四五本ある。", "四五[よんご]"),
        ("2年1組にいる。", "年[ねん]1組"),
    ],
)
def test_furigana_of_numbers(sentence: str, expected: str | None) -> None:
    text = shown(sentence)
    if expected is None:
        assert "さんぼん" not in text
    else:
        assert expected in text


def test_four_legged_is_another_word_than_four_pairs() -> None:
    assert "四[し]足[そく]" in shown("塗れ返り血に染まった四足の獣。")
    assert "4足[そく]" in shown("靴を4足買った。")


def test_counters_change_only_the_furigana() -> None:
    words = WordList.from_entries([("時間", "じかん", "N5"), ("匹", "ひき", "N4")])
    sentence = "犬が3匹いて、四時間待った。"
    tokens = tokenize(sentence)
    levels = {id(token): level for token, level in token_levels(tokens, words)}
    assert [
        (t.surface, t.dictionary_form, t.reading, t.level) for t in annotate(sentence, words)
    ] == [(t.surface, t.dictionary_form, t.reading, levels.get(id(t))) for t in tokens]


@pytest.mark.parametrize(
    ("n", "reading"),
    [
        (10000, "いちまん"),
        (15000000, "せんごひゃくまん"),
        (120000000, "いちおくにせんまん"),
        (0, None),
    ],
)
def test_large_numbers(n: int, reading: str | None) -> None:
    assert number_reading(n) == reading
