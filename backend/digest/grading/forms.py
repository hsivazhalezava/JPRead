"""Group verbs, adjectives and だ with their endings and name the forms (docs/areas/level.md,
D46)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

from digest.grading.tokeniser import Token, lemma_reading

Form = Literal[
    "polite",
    "negative",
    "past",
    "te-form",
    "without doing",
    "stem",
    "adverbial",
    "attributive",
    "passive",
    "passive or potential",
    "causative",
    "potential",
]

# By dictionary form. Sudachi has ない as an auxiliary (行かない) and an adjective (食べたくない).
_ENDINGS: dict[str, Form] = {
    "ます": "polite",
    "です": "polite",
    "ない": "negative",
    "ぬ": "negative",
    "ず": "without doing",
    "れる": "passive",  # after a godan verb or する, which have another potential
    "られる": "passive or potential",
    "せる": "causative",
    "させる": "causative",
}
# Auxiliaries that inflect like a verb and can end a clause: 行われ、
_VERB_LIKE = {"れる", "られる", "せる", "させる"}
# The potential of a verb by its last kana: 読む, 読める.
_POTENTIAL_KANA = dict(zip("うくぐすつぬぶむる", "えけげせてねべめれ", strict=True))
# Particles that are part of the verb form. Other particles are words of their own.
_TE = {"て", "で"}
_PARTICLE_ENDINGS = _TE | {"ば", "ど", "ちゃ", "じゃ", "たって", "だって", "たり", "だり"}
# Verbs that only add to the verb before them: 書かれすぎる, 起こりうる, 食べなさい.
_VERB_ENDINGS = {"すぎる", "過ぎる", "うる", "得る", "なさる"}
_SUFFIX_ENDINGS = {"形容詞的", "動詞的"}  # やすい, がる
# Conjugation types that inflect like an i-adjective. です can follow them: 行かないです.
_I_ADJECTIVE_TYPES = {"形容詞", "助動詞-ナイ", "助動詞-タイ"}

# Particle and verb of phrases that no longer mean the verb: について is not a form of つく.
# In kana only where the kanji is mostly literal: を持って, に当たって, に渡って.
_PHRASES = {
    ("に", "つく"),
    ("に", "よる"),
    ("に", "おく"),
    ("に", "於く"),
    ("に", "とる"),
    ("に", "対する"),
    ("に", "関する"),
    ("に", "従う"),
    ("に", "伴う"),
    ("に", "基づく"),
    ("に", "比べる"),
    ("に", "わたる"),
    ("に", "向ける"),
    ("に", "あたる"),
    ("に", "加える"),
    ("に", "応じる"),
    ("に", "沿う"),
    ("に", "反する"),
    ("に", "かける"),
    ("と", "する"),
    ("を", "通じる"),
    ("を", "通す"),
    ("を", "めぐる"),
    ("を", "もつ"),
}
_PHRASE_FORMS: set[Form | None] = {"stem", "polite", "te-form"}
# Phrases with a negative: にすぎない, かもしれません, にもかかわらず.
_NEGATIVE_PHRASES = {
    ("に", "すぎる"),
    ("に", "過ぎる"),
    ("も", "しれる"),
    ("も", "知れる"),
    ("も", "かかわる"),
    ("も", "関わる"),
}
_CONJUNCTIONS = {"したがう", "従う"}  # したがって at the start of a clause
# After て these make the verb literal again: 体についている.
_LITERAL_BEFORE = {"いる", "ある", "おる"}


@dataclass(frozen=True)
class WordForms:
    """A word with endings, as a range of the tokens of its text."""

    start: int
    end: int  # after the last token
    dictionary_form: str
    forms: tuple[Form | None, ...]  # in order. None for an ending without a name yet
    is_potential_verb: bool = False  # the dictionary form is itself a potential: 読める
    # Set where Sudachi's label of the first token does not fit: 必要 is a noun there, and the で
    # of ではない a particle.
    part_of_speech: str | None = None

    @property
    def is_complete(self) -> bool:
        """Whether every ending has a name. Otherwise the word stays split in the app.

        Returns:
            True if none is missing.
        """
        return None not in self.forms


# Symbols made by the tokeniser have only two parts of speech.
def _conjugation(token: Token) -> str:
    return token.pos[4] if len(token.pos) > 5 else ""


def _inflection(token: Token) -> str:
    return token.pos[5] if len(token.pos) > 5 else ""


def _is_past(token: Token) -> bool:
    return token.pos[0] == "助動詞" and token.normalized_form == "た"  # also the だ of 読んだ


def _is_da(token: Token) -> bool:
    return token.pos[0] == "助動詞" and token.normalized_form == "だ"


def _is_nai(token: Token) -> bool:
    return token.pos[0] == "形容詞" and token.dictionary_form == "ない"


def _is_arimasen(tokens: Sequence[Token]) -> bool:
    return [t.dictionary_form for t in tokens[:3]] == ["ある", "ます", "ぬ"]


def _is_ending(tokens: Sequence[Token], start: int, end: int) -> bool:
    """Whether the next token belongs to a word.

    Args:
        tokens: Tokens of the text.
        start: First token of the word.
        end: The token to look at. The one before it is part of the word.

    Returns:
        True if it does.
    """
    token, before = tokens[end], tokens[end - 1]
    kind, detail = token.pos[0], token.pos[1]
    if kind == "助動詞":
        if _is_da(token):
            return False  # 降りそう + だ
        if token.dictionary_form == "です":
            # 高いです, 行かなかったです and 行きませんでした, but not the word でしょう.
            can_be_polite = any(
                _conjugation(t) in _I_ADJECTIVE_TYPES or t.dictionary_form == "ぬ"
                for t in tokens[start:end]
            )
            return can_be_polite and _inflection(token) != "意志推量形"
        if token.dictionary_form == "まい":
            return True
        # After a complete form comes a word of its own: 行く + らしい, 行く + だろう.
        return not _inflection(before).startswith(("終止形", "連体形"))
    if kind == "助詞":
        return detail in ("接続助詞", "副助詞") and token.surface in _PARTICLE_ENDINGS
    if not _inflection(before).startswith(("連用形", "未然形", "語幹")):
        return False
    if kind == "接尾辞":
        # After the bare stem of an adjective also さ and げ: 美しさ.
        return detail in _SUFFIX_ENDINGS or _inflection(before).startswith("語幹")
    if kind == "形状詞":
        return detail == "助動詞語幹" and token.surface == "そう"
    if _is_nai(token):
        return True
    if _conjugation(before) in _I_ADJECTIVE_TYPES and _is_arimasen(tokens[end:]):
        return True  # 高くありません
    return kind == "動詞" and token.dictionary_form in _VERB_ENDINGS


def _own_forms(token: Token) -> list[Form | None]:
    """The form an ending adds: none for たら, whose name depends on its inflection, and none for
    the ある of 高くありません."""
    if token.pos[0] == "助詞":
        return ["te-form" if token.surface in _TE else None]
    if _is_past(token):
        return [] if _inflection(token).startswith("仮定形") else ["past"]
    if token.dictionary_form == "ある":
        return []
    return [_ENDINGS.get(token.dictionary_form)]


def _last_forms(token: Token) -> list[Form | None]:
    """The form that the inflection of the last part of a word adds."""
    inflection = _inflection(token)
    if inflection in ("", "*") or inflection.startswith(("終止形", "連体形")):
        return []
    if token.dictionary_form == "ず":
        return []
    if inflection == "連用形-一般" and (
        token.pos[0] == "動詞" or token.dictionary_form in _VERB_LIKE
    ):
        return ["stem"]
    if inflection == "連用形-一般" and _conjugation(token) in _I_ADJECTIVE_TYPES:
        return ["adverbial"]
    return [None]  # 行こう, 行け, 行ったら


def _with_endings(
    tokens: Sequence[Token], start: int, end: int, forms: Sequence[Form | None] = ()
) -> WordForms:
    """Add the endings that follow to a word.

    Args:
        tokens: Tokens of the text.
        start: First token of the word.
        end: After the last token that is known to be part of it.
        forms: Forms of the tokens up to there.

    Returns:
        The word. It has no forms if it is in the dictionary form.
    """
    found = list(forms)
    # Nothing joins after a particle: 読んで + いる.
    while end < len(tokens) and tokens[end - 1].pos[0] != "助詞" and _is_ending(tokens, start, end):
        found += _own_forms(tokens[end])
        end += 1
    found += _last_forms(tokens[end - 1])
    if "causative" in found:
        # 食べさせられる: made to eat
        found = ["passive" if f == "passive or potential" else f for f in found]
    # 行きませんでした is polite twice.
    named = tuple(f for i, f in enumerate(found) if f is None or f not in found[:i])
    return WordForms(start, end, tokens[start].dictionary_form, named)


def _is_potential_verb(token: Token) -> bool:
    """Whether a verb is the potential of another one, as 読める is of 読む. Sudachi has the other
    verb as the normalized form, but that can also be another spelling of the same verb (見つける,
    見付ける), so the readings are compared.

    Args:
        token: A verb.

    Returns:
        True for 読める, False for other verbs, such as 見える.
    """
    form, plain = token.dictionary_form, token.normalized_form
    kana = _POTENTIAL_KANA.get(plain[-1])
    if kana is None or not form.endswith(f"{kana}る"):
        return False
    if form == "いける":
        return False  # nearly always いけない, "must not"
    if plain == "来る" and token.reading == "これる":
        return True
    plain_reading = lemma_reading(plain, token.reading)
    return plain_reading is not None and token.reading == f"{plain_reading[:-1]}{kana}る"


def _verb(tokens: Sequence[Token], start: int) -> WordForms:
    verb = tokens[start]
    after = tokens[start + 1] if start + 1 < len(tokens) else None
    if (
        after is not None
        and after.dictionary_form == "れる"
        and _conjugation(verb).startswith(("上一段", "下一段"))
    ):
        # The colloquial potential 食べれる, which Sudachi mostly has as one token. The passive of
        # these verbs has られる.
        return _with_endings(tokens, start, start + 2, ["potential"])
    is_potential = _is_potential_verb(verb)
    word = _with_endings(tokens, start, start + 1, ["potential"] if is_potential else [])
    if is_potential and word.forms == ("potential", "stem"):
        # Sudachi reads commands such as 黙れ and 戻れ as the stem of a potential.
        return replace(word, forms=(None,))
    return replace(word, is_potential_verb=is_potential)


def _is_phrase(tokens: Sequence[Token], word: WordForms) -> bool:
    verb = word.dictionary_form
    before = tokens[word.start - 1] if word.start else None
    after = tokens[word.end] if word.end < len(tokens) else None
    if before is not None and (before.surface, verb) in _NEGATIVE_PHRASES:
        return not {"negative", "without doing"}.isdisjoint(word.forms)
    if not _PHRASE_FORMS.issuperset(word.forms):
        return False
    if before is None or before.pos[0] in ("補助記号", "空白"):
        return verb in _CONJUNCTIONS and word.forms == ("te-form",)
    if after is not None and after.pos[0] == "動詞" and after.dictionary_form in _LITERAL_BEFORE:
        return False
    return before.pos[0] == "助詞" and (before.surface, verb) in _PHRASES


def _na_adjective(tokens: Sequence[Token], start: int) -> WordForms | None:
    """静かな and 静かに. The other forms of だ after a na-adjective are words of their own."""
    token = tokens[start]
    # Sudachi has 必要 and 自由 as nouns that can be na-adjectives. そう and よう are auxiliaries.
    if not (
        (token.pos[0] == "形状詞" and token.pos[1] != "助動詞語幹")
        or (token.pos[0] == "名詞" and "形状詞可能" in token.pos)
    ):
        return None
    # In 必要に応じて the に is a particle, not a form of だ.
    if start + 1 == len(tokens) or not _is_da(tokens[start + 1]):
        return None
    form: Form
    match tokens[start + 1].surface:
        case "な":
            form = "attributive"
        case "に":
            form = "adverbial"
        case _:
            return None
    return WordForms(
        start, start + 2, token.dictionary_form, (form,), part_of_speech="na-adjective"
    )


def _da_or_desu(tokens: Sequence[Token], start: int) -> WordForms | None:
    """だった, でした, じゃない, ではない and である. A form of だ without an ending is no word
    with forms: 静かで, 学生なので."""
    token = tokens[start]
    rest = tokens[start + 1 :]
    if token.surface == "で" and rest and rest[0].surface == "は":
        # Sudachi has this で as だ or as a particle.
        if len(rest) > 1 and _is_nai(rest[1]):
            word = _with_endings(tokens, start, start + 3, ["negative"])
        elif _is_arimasen(rest[1:]):
            word = _with_endings(tokens, start, start + 3)
        else:
            return None
        return replace(word, dictionary_form="だ", part_of_speech="copula")
    if not (_is_da(token) or (token.pos[0] == "助動詞" and token.dictionary_form == "です")):
        return None
    if rest and token.surface in ("で", "じゃ", "じゃあ"):
        if _is_nai(rest[0]):
            return _with_endings(tokens, start, start + 2, ["negative"])
        if token.surface != "で" and _is_arimasen(rest):
            return _with_endings(tokens, start, start + 2)
        if token.surface == "で" and rest[0].pos[0] == "動詞" and rest[0].dictionary_form == "ある":
            word = _with_endings(tokens, start, start + 2)
            return replace(word, dictionary_form="である")
        return None
    word = _with_endings(tokens, start, start + 1)
    return word if word.end > start + 1 else None


def word_forms(tokens: Sequence[Token]) -> list[WordForms]:
    """Find the verbs, adjectives and forms of だ and です that have endings or are not in the
    dictionary form, and potential verbs such as 読める.

    Args:
        tokens: Tokens of the text, from tokenize.

    Returns:
        The words in order. Fixed phrases such as について are left out.
    """
    found = []
    start = 0
    while start < len(tokens):
        kind = tokens[start].pos[0]
        if kind == "動詞":
            word = _verb(tokens, start)
            is_shown = bool(word.forms) and not _is_phrase(tokens, word)
        elif kind == "形容詞":
            word = _with_endings(tokens, start, start + 1)
            is_shown = bool(word.forms)
        else:
            word = _na_adjective(tokens, start) or _da_or_desu(tokens, start)
            is_shown = word is not None
        if word is not None and is_shown:
            found.append(word)
        start = word.end if word is not None else start + 1
    return found
