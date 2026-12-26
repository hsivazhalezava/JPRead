"""Graph tests: glossary, grammar notes and speech of a finished draft."""

from __future__ import annotations

import gzip
import sqlite3
from collections.abc import Callable

import pytest

from digest import db_lessons
from digest.cli import _print_notes
from digest.config import Settings
from digest.grading.jmdict import jmdict_path
from digest.grading.wordlist import WordList
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    SOURCE_TEXT,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    text_of_ratio,
    translate_all,
)
from tests.graph_helpers import EASY, TWO_PATTERNS, grammar_issue, grammar_issues, know, run


def test_speech_adds_audio_credit_and_reading_marker(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    speech = FakeSpeech(settings.audio_dir, reading="ゼンゼンチガウヨミ")
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
        speech=speech,
    )
    r = outcome.result
    assert r.voice_credit == "VOICEVOX:ずんだもん"
    assert all(s.audio_path and s.audio_path.startswith("audio/") for s in r.sentences)
    assert all(s.check_reading for s in r.sentences)
    assert any("check reading of sentence 1" in m for m in messages)


def test_lesson_is_saved_without_audio_when_voicevox_is_down(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert outcome.status == "ready" and r.voice_credit is None
    assert not any(s.audio_path for s in r.sentences)
    assert any("connection refused" in m for m in messages)


def test_glossary_takes_meanings_in_context_and_lists_hard_words(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    text = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.72) + "住民が集まる。"
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [{"text": text}]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert "<words>\n住民\n</words>" in main.calls[-1][2]
    (item,) = outcome.result.glossary
    assert (item.word, item.reading, item.level) == ("住民", "じゅうみん", "N2")
    assert (item.meaning, item.meaning_source) == ("meaning of 住民", "llm")
    assert outcome.result.dictionary_credit is None
    assert outcome.result.grammar_notes[0].pattern == "が"


def translate_without_glossary(system: str, user: str, schema: type) -> dict:
    """Scripted translator answer that gives no glossary meanings.

    Args:
        system: System prompt.
        user: User prompt.
        schema: Expected output model.

    Returns:
        A Translation as a dict.
    """
    return {**translate_all(system, user, schema), "glossary": []}


# 容疑者 is missing, but its parts are there. 住民 is missing altogether.
PARTS_JMDICT = """<JMdict>
<entry><k_ele><keb>容疑</keb></k_ele><r_ele><reb>ようぎ</reb></r_ele>
<sense><gloss>suspicion</gloss></sense><sense><gloss>charge</gloss></sense></entry>
<entry><k_ele><keb>者</keb></k_ele><r_ele><reb>もの</reb></r_ele>
<sense><gloss>person (humble)</gloss></sense></entry>
<entry><k_ele><keb>者</keb></k_ele><r_ele><reb>しゃ</reb></r_ele>
<sense><gloss>person</gloss><gloss>-er</gloss></sense></entry>
</JMdict>""".encode()


def test_glossary_word_without_a_meaning_is_kept_and_compounds_use_their_parts(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    path = jmdict_path(settings.downloads_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(PARTS_JMDICT))
    add_article(conn, text=SOURCE_TEXT + "容疑者は逮捕された。")
    draft = {
        "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.72) + "容疑者と住民。",
        "topic_words": ["容疑者"],
    }
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft], "Translation": [translate_without_glossary]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    glossary = {g.word: (g.meaning, g.meaning_source) for g in outcome.result.glossary}
    assert glossary == {
        "容疑者": ("容疑 (suspicion) + 者 (person, -er)", "jmdict_parts"),
        "住民": (None, None),
    }
    assert outcome.result.dictionary_credit is not None
    assert "annotate: no meaning found for 住民, kept with its reading only" in messages


def translate_with_notes(notes: list[dict]) -> Callable[..., dict]:
    """Scripted translator answer with these grammar notes.

    Args:
        notes: The notes.

    Returns:
        The script entry.
    """
    return lambda *args: translate_all(*args) | {"grammar_notes": notes}


def grammar_note(pattern: str, examples: list[tuple[str, str]]) -> dict:
    """A note on the first sentence of the easy draft.

    Args:
        pattern: Its pattern.
        examples: Sentence and phrase of each example.

    Returns:
        The note as the model gives it.
    """
    return {
        "sentence": 1,
        "phrase": "が",
        "pattern": pattern,
        "explanation": "Subject marker.",
        "examples": [{"ja": ja, "phrase": phrase, "en": "English."} for ja, phrase in examples],
    }


def test_hard_example_is_dropped_and_the_note_stays(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    capsys: pytest.CaptureFixture[str],
) -> None:
    add_article(conn)
    notes = [
        grammar_note("〜が", [("住民が話す。", "住民が"), ("人が話す。", "人が")]),
        grammar_note("〜は", [("住民は話す。", "住民は")]),
    ]
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "Translation": [translate_with_notes(notes)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    first, second = outcome.result.grammar_notes
    (example,) = first.examples
    assert example.ja == "人が話す。" and second.examples == []
    ruby = [(r.text, r.reading) for t in example.tokens for r in t.ruby]
    assert ("人", "ひと") in ruby and "".join(text for text, _ in ruby) == example.ja
    assert any("dropped an example of 〜は" in m and "住民 (N2)" in m for m in messages)
    assert db_lessons.get_lesson(conn, outcome.run_id).grammar_notes == outcome.result.grammar_notes
    _print_notes(outcome.result)
    assert "人(ひと)が話(はな)す。" in capsys.readouterr().out


def test_an_example_may_have_a_known_hard_word(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    know(conn, words=(("住民", "じゅうみん"),))
    notes = [grammar_note("〜が", [("住民が話す。", "住民が"), ("報道が続く。", "報道が")])]
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "Translation": [translate_with_notes(notes)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    [note] = outcome.result.grammar_notes
    assert [e.ja for e in note.examples] == ["住民が話す。"]


def test_at_most_six_notes_with_two_examples(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    examples = [("人が話す。", "人が"), ("駅がある。", "駅が"), ("町がある。", "町が")]
    notes = [grammar_note(f"〜が{i}", examples) for i in range(7)]
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "Translation": [translate_with_notes(notes)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert [len(n.examples) for n in outcome.result.grammar_notes] == [2] * 6


def test_known_grammar_gets_no_note(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    know(conn, "〜によると", "〜のに", "〜上で (when doing)")
    dropped = [
        "〜によると / 〜によれば",
        "によると",
        "～ によると",
        "〜のに",
        "〜上で (when doing)",
    ]
    kept = ["〜に", "〜上で (after)", "〜ため"]
    notes = [grammar_note(p, []) for p in dropped + kept]
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "Translation": [translate_with_notes(notes)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    # Dropped before the cut to 6 notes, so all three others are there.
    assert [n.pattern for n in outcome.result.grammar_notes] == kept
    (user,) = [user for schema, _, user in main.calls if schema == "Translation"]
    assert "<known_grammar>\n〜上で (when doing)\n〜のに\n〜によると\n</known_grammar>" in user


def test_without_known_grammar_the_translator_prompt_has_no_line_about_it(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    _, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    ((system, user),) = [(s, u) for schema, s, u in main.calls if schema == "Translation"]
    assert "already knows" not in system + user and "known_" not in system + user
    assert "new_grammar" not in user
    assert user.endswith("</words>\n")


def test_the_translator_is_told_which_grammar_needs_a_note(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    know(conn, "〜ものの")
    check = grammar_issues(*TWO_PATTERNS, ("〜ため", "N3"))
    _, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [check]},
    )
    (user,) = [user for schema, _, user in main.calls if schema == "Translation"]
    assert f"<new_grammar>\n〜に加え: {EASY_SENTENCE[:6]}\n</new_grammar>" in user


def test_grammar_over_the_limit_needs_a_note_too(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY] * 3},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar_issue("N1")] * 3},
    )
    assert outcome.result.harder_than_requested is True
    (user,) = [user for schema, _, user in main.calls if schema == "Translation"]
    assert "<new_grammar>\n〜ざるを得ない: " in user


def test_a_note_has_the_level_of_the_grammar_check_if_there_is_one(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    notes = [
        grammar_note("〜に加えて / 〜に加え", []) | {"level": "N3"},
        grammar_note("〜ため", []) | {"level": "N4"},
        grammar_note("〜が", []),
    ]
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "Translation": [translate_with_notes(notes)]},
        {
            "CuratorChoice": [pick_first_candidate],
            "GrammarCheck": [grammar_issues(("〜に加え", "N2"))],
        },
    )
    assert [n.level for n in outcome.result.grammar_notes] == ["N2", "N4", None]
