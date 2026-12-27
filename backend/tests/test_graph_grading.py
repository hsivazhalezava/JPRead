"""Graph tests: which drafts pass the level and fact checks, which go back, which is published."""

from __future__ import annotations

import math
import sqlite3
from dataclasses import replace

import pytest

from digest import db_articles, db_lessons
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.runner import ResumeError
from digest.text import char_count
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    FAITHFUL,
    HARD_SENTENCE,
    SOURCE_TEXT,
    add_article,
    pick_first_candidate,
    text_of_ratio,
)
from tests.graph_helpers import (
    EASY,
    HARD,
    TWO_PATTERNS,
    grammar_issue,
    grammar_issues,
    know,
    run,
    unfaithful,
)


def test_too_hard_draft_goes_back_with_specific_words(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [HARD, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.status == "ready" and outcome.result.drafts_used == 2
    retry_prompt = main.calls[1][2]
    for word in ("報道", "抗議", "達成"):
        assert word in retry_prompt
    assert f"<previous_draft>\n{HARD['text']}\n</previous_draft>" in retry_prompt
    assert any("draft 1 too hard" in m for m in messages)
    assert any("retrying with" in m and "報道" in m for m in messages)


def test_grammar_problem_goes_back_to_simplifier(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    phrase = EASY_SENTENCE[:6]
    grammar = {
        "offending_grammar": [
            {
                "phrase": phrase,
                "pattern": "〜ざるを得ない",
                "level": "N1",
                "suggestion": "〜しかない",
            }
        ],
        "hard_unlisted_words": [],
        "estimated_level": "N2",
    }
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar, CLEAN_GRAMMAR]},
    )
    assert outcome.result.drafts_used == 2
    assert "〜ざるを得ない" in main.calls[1][2]


def test_still_too_hard_after_three_drafts_publishes_easiest_with_label(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    # Drafts 1 and 3 have three N1 words; draft 2 has one. All are within the length band.
    three_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.68) + HARD_SENTENCE}
    one_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "報道によると電車が来た。"}
    outcome, main, lite, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [three_hard, one_hard, dict(three_hard)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    r = outcome.result
    assert r.harder_than_requested is True
    assert r.drafts_used == 3 and r.chosen_draft == 2
    assert [c[0] for c in main.calls] == [
        "SimplifiedText",
        "SimplifiedText",
        "SimplifiedText",
        "FidelityCheck",
        "Translation",
    ]
    # No grammar check: the code stage never passed.
    assert [c[0] for c in lite.calls] == ["CuratorChoice", "ContentCheck"]


def test_wrong_length_alone_does_not_cost_a_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.3), "topic_words": []}
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [short]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert r.drafts_used == 1 and r.chosen_draft == 1
    assert r.harder_than_requested is False and r.length_off_target is True
    assert any(m.startswith("  ? Too short") for m in messages)


def test_length_note_goes_along_when_a_draft_is_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    short_and_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.3) + HARD_SENTENCE}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [short_and_hard, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    retry = main.calls[1][2]
    assert "報道" in retry and "If you can without making the text harder: Too short" in retry
    assert outcome.result.drafts_used == 2 and outcome.result.length_off_target is False


def test_grammar_at_the_target_level_does_not_fail_a_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar_issue("N3")]},
    )
    assert outcome.result.drafts_used == 1
    assert outcome.result.harder_than_requested is False


def test_short_article_is_simplified_at_full_length(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    n = char_count(SOURCE_TEXT)
    outcome, main, _, _ = run(
        replace(settings, full_length_chars=500),
        conn,
        words,
        {"SimplifiedText": [EASY]},  # EASY leaves out a fifth of the text
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert f"Target length: {math.floor(n * 0.9)} to {math.ceil(n * 1.1)} " in main.calls[0][2]
    assert outcome.result.drafts_used == 1 and outcome.result.length_off_target is True


def test_draft_with_too_many_unlisted_words_goes_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    unlisted = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。" * 5}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [unlisted, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.result.drafts_used == 2
    assert "words the story is about: サッカー, 野球" in main.calls[1][2]


def test_hard_unlisted_words_warn_but_do_not_fail(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn, text=SOURCE_TEXT + "震源は不明。")  # the topic word is from the source
    easy = "電車に乗る人が多い。駅は静か。来年、町で話す。"  # enough words for one to be under 10%
    text = text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.65) + easy + "震源の野球。"
    draft = {"text": text, "topic_words": ["震源"]}
    # The topic word and the name were not in the list sent to the model.
    check = {**CLEAN_GRAMMAR, "hard_unlisted_words": ["野球", "震源", "菅義偉官房長官"]}
    outcome, _, lite, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [check]},
    )
    assert outcome.result.drafts_used == 1 and outcome.result.harder_than_requested is False
    assert "<unlisted>\n野球\n</unlisted>" in lite.calls[-1][2]
    assert len(lite.calls) == 3  # the extra words did not cost a repair
    assert "  ? Hard words without a JLPT level: 野球" in messages


def test_a_length_that_rounds_to_the_limit_gets_no_label(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    # 90.4% is compared as 90%, the longest that N3 allows with the tolerance.
    draft = "町。" * 99
    add_article(conn, text=draft + "あ" * 21)
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [{"text": draft}]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    r = outcome.result
    assert r.drafts_used == 1 and 0.90 < r.length_ratio < 0.905
    assert r.harder_than_requested is False and r.length_off_target is False


def test_draft_with_unchecked_grammar_does_not_beat_a_checked_one(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    # Drafts 2 and 3 have fewer level problems on paper, but their grammar was never checked.
    hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "報道によると電車が来た。"}
    outcome, _, _, _ = run(
        replace(settings, hard_words=0),
        conn,
        words,
        {"SimplifiedText": [EASY, hard, dict(hard)]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [grammar_issue("N1")]},
    )
    r = outcome.result
    assert r.chosen_draft == 1
    assert r.harder_than_requested is True and r.length_off_target is False


def test_fewer_unlisted_words_win_when_every_draft_has_too_many(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    many = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。震源。" * 3}
    fewer = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.6) + "野球。サッカー。" * 4}
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [many, fewer, dict(many)]},
        {"CuratorChoice": [pick_first_candidate]},
    )
    assert outcome.result.harder_than_requested is True
    assert outcome.result.chosen_draft == 2


# The source says 二十三日 (the 23rd).
WRONG_NUMBER = {
    "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7)
    + "駅は静か。町の人が多い。電車は25日に走る。"
}


RIGHT_NUMBER = {
    "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7)
    + "駅は静か。町の人が多い。電車は23日に走る。"
}


def test_planted_wrong_number_is_caught_and_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [WRONG_NUMBER, RIGHT_NUMBER]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    assert "guardrail: draft 1 failed" in messages
    # The guardrail fails draft 1 in code, so the fidelity model only sees draft 2.
    assert [c[0] for c in main.calls] == [
        "SimplifiedText",
        "SimplifiedText",
        "FidelityCheck",
        "Translation",
    ]
    assert "The number 25 is not in the source" in main.calls[1][2]
    assert "電車は23日に走る" in main.calls[2][2]
    assert outcome.status == "ready" and outcome.result.chosen_draft == 2


def test_the_model_cannot_overrule_the_guardrail(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    wrong = [WRONG_NUMBER, dict(WRONG_NUMBER), dict(WRONG_NUMBER)]
    outcome, main, lite, _ = run(
        settings,
        conn,
        words,
        # Every draft is easy enough, and the model would call each one faithful.
        {"SimplifiedText": wrong, "FidelityCheck": [FAITHFUL] * 3},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    assert outcome.status == "failed" and "is faithful to the source" in outcome.error
    assert "FidelityCheck" not in [c[0] for c in main.calls]
    # The last draft is lost already, so its grammar is not checked.
    assert [c[0] for c in lite.calls].count("GrammarCheck") == 2
    assert db_articles.get_catalog_item(conn, "wikinews:1").status == "failed"


def test_relative_date_is_listed_for_the_model_and_accepted(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn, text=SOURCE_TEXT + "会社は昨年できた。")  # published on 2012-10-21
    draft = {
        "text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7)
        + "駅は静か。町の人が多い。電車は2011年に作った。"
    }
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    prompts = {schema: user for schema, _, user in main.calls}
    assert "Relative dates: 昨年 = 2011年\n" in prompts["SimplifiedText"]
    assert "Relative dates: 昨年 = 2011年\n" in prompts["FidelityCheck"]
    assert "guardrail: draft 1 passed" in messages and outcome.result.chosen_draft == 1


def test_added_name_is_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    draft = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "大阪の駅は静か。"}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft, EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    assert "The name 大阪 is not in the source" in main.calls[1][2]
    assert outcome.result.chosen_draft == 2


def test_proportion_written_another_way_is_not_sent_back(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    # From a real run: the source said 全体の1%, the draft 全体の百分の一.
    add_article(conn, text=SOURCE_TEXT + "電車の1%を使う。")
    draft = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "電車の百分の一を使う。"}
    outcome, _, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert "guardrail: draft 1 passed" in messages
    assert outcome.result.chosen_draft == 1


def test_fidelity_issue_goes_back_with_both_quotes(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    issue = {
        "kind": "claim",
        "source_quote": "試験走行を報道陣に公開した",
        "draft_quote": "新しい電車を作りました",
        "explanation": "The company showed a test run; it did not build the train that day.",
    }
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, EASY], "FidelityCheck": [{"issues": [issue]}, FAITHFUL]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 2},
    )
    retry = main.calls[2][2]
    assert '"新しい電車を作りました" (source: "試験走行を報道陣に公開した")' in retry
    assert "it did not build the train" in retry
    assert outcome.result.drafts_used == 2


def test_a_minor_fidelity_issue_does_not_fail_the_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    issue = {
        "kind": "claim",
        "source_quote": "公開した",
        "draft_quote": "見せました",
        "explanation": "Looser wording.",
        "severity": "minor",
    }
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY], "FidelityCheck": [{"issues": [issue]}]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )

    assert outcome.status == "ready"
    assert outcome.result.drafts_used == 1


def test_no_faithful_draft_fails_the_run_and_skips_the_article(
    settings: Settings, conn: sqlite3.Connection, words: WordList, cp: sqlite3.Connection
) -> None:
    add_article(conn)
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, dict(EASY), dict(EASY)], "FidelityCheck": unfaithful(3)},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR] * 3},
        cp=cp,
    )
    assert outcome.status == "failed" and not outcome.resumable
    assert "is faithful to the source" in outcome.error
    assert "Translation" not in [c[0] for c in main.calls]
    assert db_articles.get_catalog_item(conn, "wikinews:1").status == "failed"
    assert db_lessons.get_lesson(conn, outcome.run_id) is None
    with pytest.raises(ResumeError, match="is faithful to the source"):
        run(settings, conn, words, {}, {}, resume=outcome.run_id, cp=cp)


def test_after_the_last_draft_the_easiest_unchecked_drafts_are_checked(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    three_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.68) + HARD_SENTENCE}
    one_hard = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.7) + "報道によると電車が来た。"}
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {
            "SimplifiedText": [three_hard, one_hard, dict(three_hard)],
            # Draft 2 is the easiest and fails; draft 1 is next and passes.
            "FidelityCheck": [*unfaithful(1), FAITHFUL],
        },
        {"CuratorChoice": [pick_first_candidate]},
    )
    assert "fidelity: draft 2 failed" in messages and "fidelity: draft 1 passed" in messages
    assert outcome.result.chosen_draft == 1 and outcome.result.harder_than_requested
    assert [c[0] for c in main.calls].count("FidelityCheck") == 2


def test_a_draft_that_failed_fidelity_is_not_checked_again(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    # Draft 1 passes the grader and fails fidelity; drafts 2 and 3 are too hard.
    outcome, main, _, messages = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, HARD, dict(HARD)], "FidelityCheck": unfaithful(3)},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    checked = [m for m in messages if m.startswith("fidelity: draft")]
    assert checked == [
        "fidelity: draft 1 failed",
        "fidelity: draft 2 failed",
        "fidelity: draft 3 failed",
    ]
    assert outcome.status == "failed"


def test_known_grammar_above_the_target_does_not_fail_a_draft(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    know(conn, "〜ざるを得ない")
    check = {**grammar_issue("N1"), "estimated_level": "N2"}
    outcome, _, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [check]},
    )
    assert outcome.result.drafts_used == 1
    assert outcome.result.harder_than_requested is False
    assert outcome.result.estimated_level == "N2"  # the list does not change the estimate


def test_known_hard_words_do_not_fail_a_draft_and_are_not_in_the_glossary(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    add_article(conn)
    known = (("報道", "ほうどう"), ("抗議", "こうぎ"), ("達成", "たっせい"))
    know(conn, words=known)
    # Four topic words, but only 住民 needs a place, so there is no repair.
    draft = {**HARD, "topic_words": ["報道", "抗議", "達成", "住民"]}
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [draft]},
        {"CuratorChoice": [pick_first_candidate], "GrammarCheck": [CLEAN_GRAMMAR]},
    )
    assert outcome.result.drafts_used == 1 and not outcome.result.harder_than_requested
    assert "<words>\nよる\n住民\n目標\n</words>" in main.calls[-1][2]
    assert [g.word for g in outcome.result.glossary] == ["よる", "住民", "目標"]
    # The text still shows the levels of the words.
    levels = {t.dictionary_form: t.level for s in outcome.result.sentences for t in s.tokens}
    assert levels["報道"] == "N1"


@pytest.mark.parametrize(
    ("issues", "problem"),
    [
        (TWO_PATTERNS, None),
        ([*TWO_PATTERNS, ("〜によると", "N2")], None),  # known
        ([*TWO_PATTERNS, ("〜つつ", "N2")], "3 different, at most 2 allowed"),
        ([*TWO_PATTERNS, ("〜んがため", "N1")], "Grammar above N3"),
        ([("〜んがため", "N1")], "Grammar above N3"),
    ],
)
def test_two_patterns_from_the_next_level_are_allowed(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    issues: list[tuple[str, str]],
    problem: str | None,
) -> None:
    add_article(conn)
    know(conn, "〜によると")
    outcome, main, _, _ = run(
        settings,
        conn,
        words,
        {"SimplifiedText": [EASY, EASY]},
        {
            "CuratorChoice": [pick_first_candidate],
            "GrammarCheck": [grammar_issues(*issues), CLEAN_GRAMMAR],
        },
    )
    assert outcome.result.drafts_used == (2 if problem else 1)
    assert outcome.result.harder_than_requested is False
    if problem:
        retry = main.calls[1][2]
        assert problem in retry
        # Patterns within the limit are not sent back with the others.
        assert ("〜に加え" in retry) is ("Too many" in retry)
