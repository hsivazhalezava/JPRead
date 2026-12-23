"""Lessons from SCP works: the choice of a story, its prompts, terms and redactions. No network."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from digest import db, db_articles
from digest.config import REPO_ROOT, Settings
from digest.grading.rules import grade_code
from digest.grading.terms import load_terms, terms_note
from digest.grading.tokeniser import tokenize
from digest.grading.wordlist import WordList
from digest.graph.nodes.curator import MAX_ROUNDS
from tests.conftest import CLEAN_GRAMMAR, EASY_SENTENCE, SOURCE_TEXT, FakeSpeech, add_article
from tests.graph_helpers import EASY, HARD, run


def add_story(conn: sqlite3.Connection, name: str, text: str = SOURCE_TEXT) -> str:
    """Store an SCP work.

    Args:
        conn: Database connection.
        name: Page name, also used as the title.
        text: Its text.

    Returns:
        Its id.
    """
    story_id = f"scp_jp:{name}"
    add_article(conn, article_id=story_id, source="scp_jp", title=name, text=text)
    return story_id


def choice(candidate_id: str, *rejected: tuple[str, str]) -> dict:
    """A curator answer.

    Args:
        candidate_id: The chosen story, or an empty string.
        *rejected: Ids and reasons.

    Returns:
        A StoryChoice as a dict.
    """
    return {
        "candidate_id": candidate_id,
        "reason": "Clear story.",
        "content_tags": ["Horror"],
        "rejected": [{"candidate_id": i, "reason": r, "evidence": "x"} for i, r in rejected],
    }


def test_a_story_is_adapted_with_its_own_prompts_and_credit(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    settings.data_dir.mkdir(exist_ok=True)
    settings.scp_terms_path.write_text("鉄道会社: the Railway", encoding="utf-8")
    story = add_story(conn, "a", SOURCE_TEXT + "昨年の話だ。")
    lite = {"StoryChoice": [choice(story)], "GrammarCheck": [CLEAN_GRAMMAR]}

    outcome, main_llm, lite_llm, _ = run(
        settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp"
    )

    assert outcome.status == "ready" and "SCP Foundation Japan" in outcome.result.attribution
    assert "CC BY-SA 4.0" in outcome.result.attribution
    assert db_articles.get_article(conn, story).content_tags == ["horror"]
    assert "昨年の話だ。" in lite_llm.calls[0][2]  # the whole text, not only the opening
    prompts = {schema: system + user for schema, system, user in main_llm.calls}
    for schema in ("SimplifiedText", "FidelityCheck"):
        assert "SCP Foundation" in prompts[schema]
        assert "2011" not in prompts[schema]  # 昨年 is a year in the story
    assert "鉄道会社 = the Railway" in prompts["SimplifiedText"]
    assert "redaction" in prompts["FidelityCheck"]


def offered(user: str) -> list[str]:
    """Ids of the stories in a curator prompt.

    Args:
        user: User prompt.

    Returns:
        The ids, in order.
    """
    return re.findall(r"^id: (\S+)", user, re.MULTILINE)


def test_each_run_is_offered_other_stories_from_the_shortest(
    settings: Settings,
    conn: sqlite3.Connection,
    words: WordList,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = replace(settings, curator_story_pool=20)
    ids = [add_story(conn, f"s{n:02}", SOURCE_TEXT + "あ" * n) for n in range(30)]
    seen = []
    for run_id in ("first", "second"):
        monkeypatch.setattr("digest.runner.new_run_id", lambda run_id=run_id: run_id)
        lite = {
            "StoryChoice": [lambda system, user, schema: choice(offered(user)[0])],
            "GrammarCheck": [CLEAN_GRAMMAR],
        }
        _, _, lite_llm, _ = run(
            settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp"
        )
        seen.append(offered(lite_llm.calls[0][2]))
        conn.execute("UPDATE catalog_items SET status = 'unused'")  # as in a cleared database
        conn.commit()
    assert set(seen[0]) != set(seen[1])
    for sample in seen:
        assert len(sample) == settings.curator_candidates
        assert set(sample) <= set(ids[:20])


def test_rejected_stories_are_not_read_again_until_the_learner_allows_them(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    sexual, broken, good = (add_story(conn, n) for n in ("sexual", "broken", "good"))
    answer = choice(good, (sexual, "sexual_content"), (broken, "unreadable"))
    lite = {"StoryChoice": [answer], "GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, *_ = run(settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp")
    assert outcome.result.article_id == good

    outcome, _, lite_llm, _ = run(settings, conn, words, {}, {}, source="scp_jp")
    assert outcome.status == "failed" and "No stories left" in outcome.error
    assert lite_llm.calls == []

    db.set_setting(conn, "exclude", [])
    lite = {"StoryChoice": [choice(sexual)], "GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, _, lite_llm, _ = run(
        settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp"
    )
    assert outcome.result.article_id == sexual
    listed = lite_llm.calls[0][2]
    assert broken not in listed and "- sexual_content" not in listed


def test_a_rejection_keeps_the_tags_a_story_has(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    tagged, good = add_story(conn, "tagged"), add_story(conn, "good")
    db_articles.set_content_tags(conn, tagged, ["sexual_content"])
    db.set_setting(conn, "exclude", ["graphic_self_harm"])
    answer = choice(good, (tagged, "graphic_self_harm"))
    lite = {"StoryChoice": [answer], "GrammarCheck": [CLEAN_GRAMMAR]}
    run(settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp")

    assert db_articles.get_article(conn, tagged).content_tags == [
        "graphic_self_harm",
        "sexual_content",
    ]
    left = db_articles.sample_shortest_unused(
        conn, "scp_jp", 8, seed="x", without_tags=["sexual_content"], pool=200
    )
    assert left == []


def test_stories_that_were_not_imported_are_asked_for(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    outcome, *_ = run(settings, conn, words, {}, {}, source="scp_jp")
    assert outcome.status == "failed" and "digest import scp" in outcome.error


def test_more_stories_are_read_when_all_are_rejected_up_to_a_limit(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    ids = [add_story(conn, f"s{n}") for n in range(settings.curator_candidates * MAX_ROUNDS)]

    def reject_all(system: str, user: str, schema: type) -> dict:
        return choice("", *((i, "unreadable") for i in offered(user)))

    outcome, _, lite_llm, _ = run(
        settings, conn, words, {}, {"StoryChoice": [reject_all] * MAX_ROUNDS}, source="scp_jp"
    )
    assert outcome.status == "failed" and "start a new lesson" in outcome.error
    assert len(lite_llm.calls) == MAX_ROUNDS
    read = [i for _, _, user in lite_llm.calls for i in offered(user)]
    assert sorted(read) == sorted(ids)  # none twice


@pytest.mark.parametrize(
    ("bad", "error"),
    [
        (choice("scp_jp:a", ("scp_jp:a", "unreadable")), "also in rejected"),
        (choice(""), "not every candidate is rejected"),
        (choice("scp_jp:z"), "not one of the listed ids"),
        (choice("scp_jp:a", ("scp_jp:z", "unreadable")), "not one of the listed ids"),
        (choice("scp_jp:a", ("scp_jp:b", "graphic_self_harm")), "not one of the listed reasons"),
    ],
)
def test_an_inconsistent_choice_is_repaired(
    settings: Settings, conn: sqlite3.Connection, words: WordList, bad: dict, error: str
) -> None:
    db.set_setting(conn, "exclude", ["sexual_content"])
    good = [add_story(conn, n) for n in ("a", "b")][0]
    lite = {"StoryChoice": [bad, choice(good)], "GrammarCheck": [CLEAN_GRAMMAR]}
    outcome, _, lite_llm, _ = run(
        settings, conn, words, {"SimplifiedText": [EASY]}, lite, source="scp_jp"
    )
    assert outcome.result.article_id == good
    assert error in lite_llm.calls[1][2]


def test_ruby_readings_are_shown_and_kana_ones_are_spoken(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    story = add_story(conn, "a", "\\（灯|ひ\\）を見た。\\（駅|Station\\）（古い駅）だ。")
    speech = FakeSpeech(settings.audio_dir)
    outcome, main_llm, lite_llm, _ = run(
        settings,
        conn,
        words,
        {},
        {"StoryChoice": [choice(story)]},
        level="N1",
        source="scp_jp",
        speech=speech,
    )
    lesson = outcome.result
    assert lesson.text == lesson.source_text == "灯（ひ）を見た。駅（Station）（古い駅）だ。"
    assert [s.ja for s in lesson.sentences] == ["灯（ひ）を見た。", "駅（Station）（古い駅）だ。"]
    assert speech.spoken == ["ひを見た。", "駅（古い駅）だ。"]
    for prompt in (lite_llm.calls[0][2], main_llm.calls[0][2]):
        assert "灯（ひ）を見た。" in prompt


def test_redactions_are_symbols_and_do_not_swallow_the_full_stop() -> None:
    tokens = tokenize("駅だ。██人は██で走る。")
    assert "".join(t.surface for t in tokens) == "駅だ。██人は██で走る。"
    assert [t.surface for t in tokens].count("██") == 2
    assert not any(t.is_content_word for t in tokens if "█" in t.surface)


def test_terms_do_not_count_against_the_level(words: WordList) -> None:
    draft = EASY_SENTENCE + "住民の抗議。"
    graded = {
        terms: grade_code(draft, draft, "N4", words, stretch_words=5, terms=terms)
        for terms in ((), ("住民の抗議",), ("住民",))
    }
    assert [len(r.offending_words) for r in graded.values()] == [2, 0, 1]


def test_terms_of_a_story_are_not_graded_and_reach_the_translator(
    settings: Settings, conn: sqlite3.Connection, words: WordList
) -> None:
    settings.data_dir.mkdir(exist_ok=True)
    terms = "住民: the Residents\n抗議: protest\n報道: report\n目標: goal\n達成: success\n"
    settings.scp_terms_path.write_text(terms, encoding="utf-8")
    lite = {"StoryChoice": [choice(add_story(conn, "a"))], "GrammarCheck": [CLEAN_GRAMMAR]}

    # Without the terms this draft is too hard, and a second one would be asked for.
    outcome, main_llm, _, _ = run(
        settings, conn, words, {"SimplifiedText": [HARD]}, lite, source="scp_jp"
    )

    assert outcome.status == "ready" and outcome.result.drafts_used == 1
    translator = next(user for schema, _, user in main_llm.calls if schema == "Translation")
    assert "住民 = the Residents" in translator


def test_terms_file(tmp_path: Path) -> None:
    assert load_terms(tmp_path / "none.yaml") == {}
    terms = load_terms(REPO_ROOT / "data" / "scp_terms.yaml")
    assert terms_note("財団は安全だ。", terms) == "財団 = the Foundation"
    assert terms_note("駅", terms) == "none"
