from __future__ import annotations

import io
from pathlib import Path

import pytest

from digest.grading import glossary
from digest.grading.common import build_index, meanings
from digest.grading.glossary import (
    GlossaryWord,
    dictionary_meaning,
    glossary_words,
    meaning_from_parts,
    word_parts,
)
from digest.grading.wordlist import WordList
from tests.conftest import WORDS


def test_words_above_the_target_and_unlisted_ones_up_to_a_limit() -> None:
    words = WordList.from_entries(WORDS)
    text = "住民は電車に乗る。報道でサッカーと野球も多い。"
    found = glossary_words(text, "N3", words, [], max_unlisted=1)
    assert [(w.word, w.level) for w in found] == [
        ("住民", "N2"),
        ("報道", "N1"),
        ("サッカー", None),
    ]
    assert found[2].reading == "サッカー"  # no reading shown for a word without kanji


def test_n1_lesson_lists_n1_words() -> None:
    found = glossary_words("住民が報道を見た。", "N1", WordList.from_entries(WORDS), [], 0)
    assert [w.word for w in found] == ["報道"]


JMDICT = """<JMdict>
<entry><k_ele><keb>住民</keb></k_ele><r_ele><reb>じゅうみん</reb></r_ele>
<sense><gloss>citizens</gloss><gloss>inhabitants</gloss><gloss>residents</gloss></sense>
<sense><gloss>population</gloss></sense></entry>
<entry><k_ele><keb>怪我</keb></k_ele><r_ele><reb>けが</reb></r_ele>
<sense><gloss>injury</gloss></sense></entry>
<entry><r_ele><reb>けが</reb></r_ele><sense><gloss>kana-only entry</gloss></sense></entry>
<entry><k_ele><keb>方</keb></k_ele><r_ele><reb>かた</reb></r_ele>
<sense><gloss>person</gloss></sense></entry>
<entry><k_ele><keb>方</keb></k_ele><r_ele><reb>ほう</reb></r_ele>
<sense><gloss>direction</gloss><gloss>way</gloss></sense><sense><gloss>side</gloss></sense>
<sense><gloss>area</gloss></sense><sense><gloss>fourth sense</gloss></sense></entry>
<entry><k_ele><keb>上手</keb></k_ele><r_ele><reb>じょうず</reb></r_ele><r_ele><reb>うわて</reb></r_ele>
<sense><stagr>うわて</stagr><gloss>upper part</gloss></sense>
<sense><gloss>skillful</gloss></sense></entry>
</JMdict>""".encode()


@pytest.fixture
def jmdict(tmp_path: Path) -> Path:
    """Index of the JMDICT sample.

    Args:
        tmp_path: Test directory.

    Returns:
        The index file.
    """
    index = tmp_path / "jmdict.sqlite"
    build_index(io.BytesIO(JMDICT), index, "test")
    return index


def test_meanings_use_up_to_three_senses_of_the_entry_with_the_reading(jmdict: Path) -> None:
    wanted = {"住民": "じゅうみん", "方": "ほう", "無い": "ない"}
    assert meanings(jmdict, wanted) == {
        "住民": "citizens, inhabitants; population",
        "方": "direction, way; side; area",
    }


def test_kana_entry_wins_and_restricted_senses_are_skipped(jmdict: Path) -> None:
    wanted = {"けが": "けが", "上手": "じょうず"}
    assert meanings(jmdict, wanted) == {
        "けが": "kana-only entry",
        "上手": "skillful",
    }


def test_word_parts_from_one_token_or_several() -> None:
    assert [(p.word, p.reading) for p in word_parts("容疑者")] == [
        ("容疑", "ようぎ"),
        ("者", "しゃ"),
    ]
    assert [p.word for p in word_parts("新型車両")] == ["新型", "車両"]
    assert word_parts("住民") == []


def test_meaning_from_parts_needs_every_part() -> None:
    parts = [GlossaryWord("容疑", "ようぎ", None), GlossaryWord("者", "しゃ", None)]
    meanings = {"容疑": "suspicion; charge", "者": "person"}
    assert meaning_from_parts(parts, meanings) == "容疑 (suspicion) + 者 (person)"
    assert meaning_from_parts(parts, {"容疑": "suspicion"}) is None
    assert meaning_from_parts([], meanings) is None


def test_dictionary_meaning_of_a_word_then_of_its_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = {"容疑": "suspicion; charge", "者": "person", "住民": "residents"}
    monkeypatch.setattr(
        glossary,
        "lookup_meanings",
        lambda path, wanted: {w: found[w] for w in wanted if w in found},
    )
    assert dictionary_meaning(tmp_path, "住民", "じゅうみん") == ("residents", "jmdict")
    assert dictionary_meaning(tmp_path, "容疑者", "ようぎしゃ") == (
        "容疑 (suspicion) + 者 (person)",
        "jmdict_parts",
    )
    assert dictionary_meaning(tmp_path, "赤福", "あかふく") == (None, None)


def test_dictionary_meaning_without_jmdict(tmp_path: Path) -> None:
    assert dictionary_meaning(tmp_path, "住民", "じゅうみん") == (None, None)
