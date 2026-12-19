from __future__ import annotations

import pytest

from digest.text import char_count, length_ratio, split_parts, split_sentences


def test_char_count_ignores_whitespace() -> None:
    assert char_count("日本 の\n会社　です。") == 8


def test_length_ratio() -> None:
    assert length_ratio("あいう", "あいうえおかきくけこ") == 0.3


def test_split_sentences_keeps_quotes_together() -> None:
    text = "彼は「行く。待って！」と言った。次の文です。\n新しい段落？はい。"
    assert split_sentences(text) == [
        "彼は「行く。待って！」と言った。",
        "次の文です。",
        "新しい段落？",
        "はい。",
    ]


def test_split_sentences_keeps_runs_of_marks() -> None:
    assert split_sentences("本当？！そうだ。") == ["本当？！", "そうだ。"]


def test_short_text_is_one_part() -> None:
    assert split_parts("段落一。\n\n段落二。", 1200) == ["段落一。\n\n段落二。"]


def test_long_text_splits_at_paragraphs_into_even_parts() -> None:
    paragraphs = ["あ" * 400 for _ in range(7)]  # 2,800 characters -> 2 parts
    parts = split_parts("\n\n".join(paragraphs), 1200)
    assert len(parts) == 2
    assert "\n\n".join(parts) == "\n\n".join(paragraphs)  # nothing lost or cut
    sizes = [char_count(p) for p in parts]
    assert max(sizes) - min(sizes) <= 400


def test_a_paragraph_of_about_one_part_is_not_cut() -> None:
    text = "駅は静か。" * 340  # 1,700 characters
    assert split_parts(text, 1200) == [text]


@pytest.mark.parametrize("separator", ["", "\n"])
def test_a_longer_paragraph_is_cut_between_sentences_or_lines(separator: str) -> None:
    sentences = [f"{n}番目の駅は「静か。きれい。」と言われた。" for n in range(200)]
    text = separator.join(sentences)
    parts = split_parts(text, 1200)
    assert len(parts) == round(char_count(text) / 1200)
    assert [s for part in parts for s in split_sentences(part)] == sentences  # nothing lost
    assert max(map(char_count, parts)) < 1.5 * 1200


def test_a_single_long_sentence_stays_whole() -> None:
    text = "あ" * 3000
    assert split_parts(text, 1200) == [text]
