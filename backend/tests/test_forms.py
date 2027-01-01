from __future__ import annotations

import pytest
from typer.testing import CliRunner

from digest import cli
from digest.grading.forms import word_forms
from digest.grading.tokeniser import tokenize


def forms_in(text: str) -> list[tuple[str, tuple[str | None, ...]]]:
    """The words with forms, as written."""
    tokens = tokenize(text)
    return [
        ("".join(t.surface for t in tokens[w.start : w.end]), w.forms) for w in word_forms(tokens)
    ]


@pytest.mark.parametrize(
    ("text", "word", "forms"),
    [
        ("駅へ行きます。", "行きます", ("polite",)),
        ("駅へ行かない。", "行かない", ("negative",)),
        ("駅へ行きません。", "行きません", ("polite", "negative")),
        ("駅へ行かぬ。", "行かぬ", ("negative",)),
        ("何も知らん。", "知らん", ("negative",)),
        ("駅へ行かないです。", "行かないです", ("negative", "polite")),
        ("駅へ行かなかったです。", "行かなかったです", ("negative", "past", "polite")),
        ("駅へ行った。", "行った", ("past",)),
        ("本を読んだ。", "読んだ", ("past",)),
        ("駅へ行きませんでした。", "行きませんでした", ("polite", "negative", "past")),
        ("急いで食べる。", "急いで", ("te-form",)),
        ("神に問うて", "問うて", ("te-form",)),
        ("駅へ行かなくて困る。", "行かなくて", ("negative", "te-form")),
        ("駅へ行かないで", "行かないで", ("negative", "te-form")),
        ("駅へ行かず、", "行かず", ("without doing",)),
        ("食べながら話す。", "食べ", ("stem",)),
        ("本を読み、", "読み", ("stem",)),
    ],
)
def test_verb_forms_have_their_names(text: str, word: str, forms: tuple[str, ...]) -> None:
    assert forms_in(text) == [(word, forms)]


@pytest.mark.parametrize(
    ("text", "word", "forms"),
    [
        ("山が高いです。", "高いです", ("polite",)),
        ("山が高くありません。", "高くありません", ("polite", "negative")),
        ("山が高くありませんでした。", "高くありませんでした", ("polite", "negative", "past")),
        ("山が高くない。", "高くない", ("negative",)),
        ("味がよくない。", "よくない", ("negative",)),
        ("山が高くないです。", "高くないです", ("negative", "polite")),
        ("山が高かった。", "高かった", ("past",)),
        ("味がよかった。", "よかった", ("past",)),
        ("山が高かったです。", "高かったです", ("past", "polite")),
        ("山が高くなかった。", "高くなかった", ("negative", "past")),
        ("金がなかった。", "なかった", ("past",)),
        ("山が高くて", "高くて", ("te-form",)),
        ("朝早く起きる。", "早く", ("adverbial",)),
        ("駅へ行かなくなる。", "行かなく", ("negative", "adverbial")),
        ("静かな町", "静かな", ("attributive",)),
        ("静かに話す。", "静かに", ("adverbial",)),
        ("必要な物", "必要な", ("attributive",)),  # a noun in Sudachi
        ("経済的に見る。", "経済的に", ("adverbial",)),
    ],
)
def test_adjective_forms_have_their_names(text: str, word: str, forms: tuple[str, ...]) -> None:
    assert forms_in(text) == [(word, forms)]


@pytest.mark.parametrize(
    ("text", "word", "forms"),
    [
        ("学生だった。", "だった", ("past",)),
        ("学生でした。", "でした", ("past",)),
        ("静かだった。", "だった", ("past",)),
        ("学生じゃない。", "じゃない", ("negative",)),
        ("学生じゃないです。", "じゃないです", ("negative", "polite")),
        ("学生じゃありません。", "じゃありません", ("polite", "negative")),
        ("学生ではない。", "ではない", ("negative",)),
        ("静かではない。", "ではない", ("negative",)),
        ("学生ではなかった。", "ではなかった", ("negative", "past")),
        ("学生ではなく", "ではなく", ("negative", "adverbial")),
        ("学生ではありません。", "ではありません", ("polite", "negative")),
        ("学生ではありませんでした。", "ではありませんでした", ("polite", "negative", "past")),
        ("学生でない人", "でない", ("negative",)),
    ],
)
def test_forms_of_da_have_their_names(text: str, word: str, forms: tuple[str, ...]) -> None:
    tokens = tokenize(text)
    (found,) = word_forms(tokens)
    assert "".join(t.surface for t in tokens[found.start : found.end]) == word
    assert found.dictionary_form == ("です" if word == "でした" else "だ")
    assert found.forms == forms


@pytest.mark.parametrize(
    "text",
    [
        *("学生だ。", "学生です。", "学生なので", "学生なのに", "学生でしょう。", "学生なら"),
        *("静かだ。", "静かで", "猫のような", "東京では", "学生でもない。"),
        *("山が高い。", "山が高いだろう。", "多くの人"),
    ],
)
def test_words_without_a_form(text: str) -> None:
    assert forms_in(text) == []


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("故障して止まった。", ["して", "止まった"]),  # 故障 is a word of its own
        ("本を読んでいた。", ["読んで", "いた"]),
        ("駅へ行ったらしい。", ["行った"]),
        ("駅へ行くだろう。", []),
        ("駅へ行く。", []),
        ("本を読んだのでした。", ["読んだ", "でした"]),
        ("何も飲まずに寝る。", ["飲まず"]),
        ("██した。", ["した"]),  # a symbol without the usual parts of speech
        ("真摯（しんし）に話した。", ["話した"]),
        ("学生だったのだ。", ["だった"]),
        ("静かなので", ["静かな"]),
        ("必要に応じて行った。", ["行った"]),
        ("山が高くはない。", ["高く"]),
        ("雨が降りそうだった。", ["降りそう", "だった"]),
    ],
)
def test_what_is_one_word(text: str, words: list[str]) -> None:
    assert [word for word, _ in forms_in(text)] == words


@pytest.mark.parametrize(
    "text",
    [
        *("これについて", "人によって", "人により", "東京において", "私にとって", "私に対して"),
        *("東京に関して", "規則に従って", "変化に伴って", "事実に基づいて", "昨日に比べて"),
        *("一年にわたって", "明日に向けて", "会議にあたって", "雨に加えて", "人に応じて"),
        *("道に沿って", "予想に反して", "夜にかけて", "冗談にすぎない", "先生として"),
        *("一年を通じて", "一年を通して", "土地をめぐって", "これをもって", "雨かもしれない"),
        *(
            "変化に伴い、",
            "これにつきまして",
            "雨かもしれません",
            "雨にもかかわらず",
            "したがって、",
        ),
    ],
)
def test_fixed_phrases_get_no_form(text: str) -> None:
    assert forms_in(text) == []


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("体についている。", "ついて"),
        ("中止するとしている。", "して"),
        ("本を持って", "持って"),
        ("彼も関わった。", "関わった"),
        ("人が従って", "従って"),
    ],
)
def test_the_same_verbs_outside_the_phrases_have_forms(text: str, word: str) -> None:
    assert forms_in(text)[0][0] == word


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("肉が食べたかった。", "食べたかった"),
        ("肉を食べたくない。", "食べたくない"),
        ("本を読んでる。", "読んでる"),
        ("駅へ行けば", "行けば"),
        ("駅へ行ったら", "行ったら"),
        ("駅へ行こう。", "行こう"),
        ("黙れ。", "黙れ"),  # a command, which Sudachi reads as 黙れる
        ("駅へ行くまい。", "行くまい"),
        ("本を読んだり", "読んだり"),
        ("字が書きやすい。", "書きやすい"),
        ("肉を食べなさい。", "食べなさい"),
        ("雨が降りそうだ。", "降りそう"),
        ("山が高ければ", "高ければ"),
        ("山が高すぎる。", "高すぎる"),
        ("花の美しさ", "美しさ"),
        ("味がよさそうだ。", "よさそう"),
        ("学生だったら", "だったら"),
        ("学生であろう。", "であろう"),
    ],
)
def test_an_ending_without_a_name_makes_the_word_incomplete(text: str, word: str) -> None:
    tokens = tokenize(text)
    (found,) = word_forms(tokens)
    assert "".join(t.surface for t in tokens[found.start : found.end]) == word
    assert not found.is_complete


@pytest.mark.parametrize(
    ("text", "word", "forms"),
    [
        ("本が読まれる。", "読まれる", ("passive",)),
        ("本が作られました。", "作られました", ("passive", "polite", "past")),
        ("会議が中止される。", "される", ("passive",)),
        ("会議が行われ、", "行われ", ("passive", "stem")),
        ("肉が食べられる。", "食べられる", ("passive or potential",)),
        ("先生が来られた。", "来られた", ("passive or potential", "past")),
        ("駅へ行かせる。", "行かせる", ("causative",)),
        ("肉を食べさせる。", "食べさせる", ("causative",)),
        ("人を楽しませた。", "楽しませた", ("causative", "past")),
        ("仕事をさせる。", "させる", ("causative",)),
        ("肉を食べさせられる。", "食べさせられる", ("causative", "passive")),
        ("駅へ行かせられた。", "行かせられた", ("causative", "passive", "past")),
    ],
)
def test_passive_and_causative_have_their_names(
    text: str, word: str, forms: tuple[str, ...]
) -> None:
    assert forms_in(text) == [(word, forms)]


@pytest.mark.parametrize(
    ("text", "word", "dictionary_form", "forms"),
    [
        ("本が読める。", "読める", "読める", ("potential",)),
        ("駅へ行ける。", "行ける", "行ける", ("potential",)),
        ("本が買えません。", "買えません", "買える", ("potential", "polite", "negative")),
        ("肉が食べれない。", "食べれない", "食べれる", ("potential", "negative")),
        ("駅へ来れない。", "来れない", "来れる", ("potential", "negative")),
        ("本をもらえた。", "もらえた", "もらえる", ("potential", "past")),
    ],
)
def test_a_potential_verb_is_a_word_of_its_own(
    text: str, word: str, dictionary_form: str, forms: tuple[str, ...]
) -> None:
    tokens = tokenize(text)
    (found,) = word_forms(tokens)
    assert "".join(t.surface for t in tokens[found.start : found.end]) == word
    assert (found.dictionary_form, found.forms) == (dictionary_form, forms)
    assert found.is_potential_verb


def test_a_potential_that_sudachi_splits_is_a_form_of_its_verb() -> None:
    [word] = word_forms(tokenize("肉が食べれる。"))  # 食べ + れる
    assert (word.dictionary_form, word.forms) == ("食べる", ("potential",))
    assert not word.is_potential_verb


@pytest.mark.parametrize(
    ("text", "surface", "forms"),
    [
        ("学生である。", "である", ()),
        ("学生であった。", "であった", ("past",)),
        ("学生であり、", "であり", ("stem",)),
    ],
)
def test_dearu_is_a_dictionary_form(text: str, surface: str, forms: tuple[str, ...]) -> None:
    tokens = tokenize(text)
    [word] = word_forms(tokens)
    assert "".join(t.surface for t in tokens[word.start : word.end]) == surface
    assert (word.dictionary_form, word.forms) == ("である", forms)


@pytest.mark.parametrize(
    "text",
    [
        *("山が見える。", "本が売れる。", "声が聞こえる。", "名前をわすれる。", "駅を見つける。"),
        *("本をくれる。", "本をあげる。", "英語ができる。", "仕事を続ける。"),
    ],
)
def test_verbs_that_only_look_like_a_potential(text: str) -> None:
    assert forms_in(text) == []


def test_ikenai_is_not_a_potential() -> None:
    assert forms_in("肉を食べてはいけない。")[1] == ("いけない", ("negative",))


def test_command_prints_the_forms_of_a_sentence() -> None:
    result = CliRunner().invoke(
        cli.app, ["forms", "昨日は行かなかった。肉が食べたい。字が読めた。"]
    )
    assert result.exit_code == 0, result.exception
    assert "行かなかった (行く): negative, past" in result.stdout
    assert "食べたい (食べる): ?" in result.stdout
    assert "読めた (読める): potential, past" in result.stdout
