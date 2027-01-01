from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from digest.grading.tokeniser import shown_reading, tokenize


def test_threads_can_tokenize_at_the_same_time() -> None:
    # The server looks up words while a lesson is made. Sudachi refuses to share a tokenizer.
    texts = ["日本の会社が新しい電車を作りました。" * 5, "容疑者は駅で話した。" * 5] * 200
    expected = {text: tokenize(text) for text in texts}
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(tokenize, texts)) == [expected[text] for text in texts]


@pytest.mark.parametrize(
    ("text", "form", "reading"),
    [
        ("寒さを感じた。", "感じる", "かんじる"),
        ("神を信じない。", "信じる", "しんじる"),
        # The old verb, where the text has it.
        ("寒さを感ずる。", "感ずる", "かんずる"),
        ("寒さを感ずれば。", "感ずる", "かんずる"),
        ("寒さを感ぜず。", "感ずる", "かんずる"),
        # Other verbs in ずる.
        ("板を削った。", "削る", "けずる"),
        ("席を譲った。", "譲る", "ゆずる"),
    ],
)
def test_jiru_verbs_are_not_taken_for_old_zuru_verbs(text: str, form: str, reading: str) -> None:
    verb = tokenize(text)[2]
    assert (verb.dictionary_form, verb.reading) == (form, reading)


@pytest.mark.parametrize(
    ("text", "reading"),
    [
        ("何もない。", "なに"),
        ("何か食べる。", "なに"),
        ("何を食べる。", "なに"),
        ("何が好きですか。", "なに"),
        ("何に使うの。", "なに"),
        ("何より大事だ。", "なに"),
        ("何食べる。", "なに"),
        ("何それ。", "なに"),
        ("それは何？", "なに"),
        ("何", "なに"),
        ("何味がいい。", "なに"),
        ("何駅ですか。", "なに"),
        ("何一つない。", "なに"),
        ("何の話ですか。", "なん"),
        ("何で行くの。", "なん"),
        ("何でも食べる。", "なん"),
        ("何ですか。", "なん"),
        ("何だろう。", "なん"),
        ("何なのか。", "なん"),
        ("何と言った。", "なん"),
        ("何じゃと。", "なん"),
        ("何ぞ用か。", "なん"),
        ("何層もある。", "なん"),
        ("何種類もある。", "なん"),
        ("一体何十人、いや、", "なん"),
        # As Sudachi reads them.
        ("何か月もかかる。", "なん"),
        ("何らかの理由。", "なん"),
        ("何人いますか。", "なんにん"),
        ("何十人もいる。", "なんじゅう"),
        ("何色が好き。", "なにいろ"),
        ("何者だ。", "なにもの"),
        ("何にもない。", "なんに"),
    ],
)
def test_reading_of_nani(text: str, reading: str) -> None:
    token = next(t for t in tokenize(text) if "何" in t.surface)
    assert (token.reading, token.surface_reading) == (reading, reading)


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("選手（アメリカ）が", ["選手"]),
        ("選手（男子）が", ["選手", "男子"]),
        ("真摯（しんし）な人", ["真摯", "人"]),
        ("真摯(しんし)な人", ["真摯", "人"]),
        ("彼（ら）の一生懸命（いっしょうけんめい）", ["彼", "一生懸命"]),
        ("ここ（いえ）の人", ["ここ", "いえ", "人"]),  # not after kanji
    ],
)
def test_brackets_are_not_part_of_the_word_before(text: str, words: list[str]) -> None:
    tokens = tokenize(text)
    assert "".join(t.surface for t in tokens) == text
    assert [t.surface for t in tokens if t.is_content_word] == words


@pytest.mark.parametrize(
    ("word", "reading", "shown"),
    [
        ("ヘリコプター", "へりこぷたー", "ヘリコプター"),
        ("消しゴム", "けしごむ", "けしごむ"),
        ("サボる", "サボる", "さぼる"),
        ("ねこ", "ねこ", "ねこ"),
        ("種", "シュ", "しゅ"),
    ],
)
def test_only_a_word_in_katakana_has_a_katakana_reading(
    word: str, reading: str, shown: str
) -> None:
    assert shown_reading(word, reading) == shown


@pytest.mark.parametrize(
    ("sentence", "surface", "label"),
    [
        ("本を読む。", "本", "noun"),
        ("東京へ行く。", "東京", "proper noun"),
        ("2023年", "2023", "number"),
        ("それは何。", "それ", "pronoun"),
        ("本を読む。", "読む", "verb"),
        ("美しい花", "美しい", "i-adjective"),
        ("静かな町", "静か", "na-adjective"),
        ("とても大きい。", "とても", "adverb"),
        ("この本", "この", "prenominal"),
        ("しかし、雨だ。", "しかし", "conjunction"),
        ("ああ、そうか。", "ああ", "interjection"),
        ("本を読む。", "を", "particle"),
        ("本を読みます。", "ます", "auxiliary"),
        ("雨が降りそうです。", "そう", "auxiliary"),
        ("読めるようだ。", "よう", "auxiliary"),
        ("雨だ。", "だ", "copula"),
        ("雨でした。", "でし", "copula"),
        ("本を読んだ。", "だ", "auxiliary"),  # the past ending
        ("お茶", "お", "prefix"),
        ("新しさ", "さ", "suffix"),
        ("雨だ。", "。", None),
        ("雨だ 。", " ", None),
        ("██だ。", "██", None),
    ],
)
def test_part_of_speech(sentence: str, surface: str, label: str | None) -> None:
    token = next(t for t in tokenize(sentence) if t.surface == surface)
    assert token.part_of_speech == label
