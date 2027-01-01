from __future__ import annotations

import sqlite3

import pytest
from typer.testing import CliRunner

from digest import cli, db_lessons
from digest.config import Settings
from digest.grading import furigana
from digest.grading.wordlist import WordList
from digest.models import (
    Book,
    GlossaryItem,
    Lesson,
    LessonExample,
    LessonGrammarNote,
    LessonToken,
    Sentence,
    SentenceFeedback,
)
from digest.sync import sync_lesson, sync_lessons
from tests.conftest import WORDS, add_article

TEXT = "会社は目標を達成した。"
EXAMPLE = "ヘリコプターが町に来た。"


def old_tokens(ja: str, words: WordList) -> list[LessonToken]:
    """Tokens as older lessons have them: katakana words read in hiragana, and no part of speech,
    content words or forms."""
    return [
        t.model_copy(
            update={
                "part_of_speech": None,
                "is_content_word": False,
                "forms": [],
                "endings": 0,
                "reading": "へりこぷたー" if t.surface == "ヘリコプター" else t.reading,
            }
        )
        for t in furigana.annotate(ja, words)
    ]


def make_lesson(conn: sqlite3.Connection, words: WordList, lesson_id: str = "old") -> Lesson:
    """Save a lesson with old tokens."""
    article = add_article(conn)
    lesson = Lesson(
        id=lesson_id,
        lesson_date="2026-12-17",
        article_id=article.id,
        title=article.title,
        url=article.url,
        published_on=article.published_on,
        part=1,
        parts_total=1,
        target_level="N3",
        estimated_level="N3",
        harder_than_requested=False,
        length_off_target=False,
        drafts_used=1,
        chosen_draft=1,
        text=TEXT,
        source_text=article.text,
        sentences=[
            Sentence(
                index=1,
                ja=TEXT,
                tokens=old_tokens(TEXT, words),
                en="The company reached its goal.",
                audio_path="audio/a.wav",
                check_reading=True,
            )
        ],
        glossary=[
            GlossaryItem(
                word="目標", reading="もくひょう", level="N2", meaning="goal", meaning_source="llm"
            )
        ],
        grammar_notes=[
            LessonGrammarNote(
                sentence=1,
                phrase="達成した",
                pattern="〜た",
                explanation="Past.",
                examples=[
                    LessonExample(
                        ja=EXAMPLE,
                        phrase="来た",
                        en="A helicopter came to the town.",
                        tokens=old_tokens(EXAMPLE, words),
                    )
                ],
            )
        ],
        length_ratio=0.8,
        attribution="test",
        voice_credit="VOICEVOX:test",
        generated_in_dev_mode=False,
    )
    db_lessons.save_lesson(conn, lesson)
    return lesson


def stored(conn: sqlite3.Connection) -> list[tuple]:
    """Everything the database has about lessons and what the learner did in them."""
    tables = ("lessons", "lesson_progress", "lesson_ratings", "coach_feedback")
    return [tuple(r) for table in tables for r in conn.execute(f"SELECT * FROM {table}")]


def without_words(lesson: Lesson) -> dict:
    """The lesson without what a sync may change."""
    data = lesson.model_dump()
    for text in [*data["sentences"], *(e for n in data["grammar_notes"] for e in n["examples"])]:
        del text["tokens"]
    for item in data["glossary"]:
        del item["reading"], item["level"]
    return data


def test_words_of_sentences_and_grammar_examples_are_worked_out_again(
    conn: sqlite3.Connection, words: WordList
) -> None:
    make_lesson(conn, words)

    [result] = sync_lessons(conn, words)

    lesson = db_lessons.get_lesson(conn, "old")
    [example] = lesson.grammar_notes[0].examples
    assert lesson.sentences[0].tokens == furigana.annotate(TEXT, words)
    assert example.tokens == furigana.annotate(EXAMPLE, words)
    assert example.tokens[0].part_of_speech == "noun" and example.tokens[0].is_content_word
    assert example.tokens[0].reading == "ヘリコプター"
    assert result.changes["reading"] == 1 and result.changes["part_of_speech"] > 0
    assert result.changes["forms"] == result.changes["endings"] == 2  # 達成した and 来た


def test_a_changed_level_reaches_the_words_and_the_glossary(
    conn: sqlite3.Connection, words: WordList
) -> None:
    make_lesson(conn, words)
    easier = WordList.from_entries(
        [(w, r, "N4" if w == "目標" else level) for w, r, level in WORDS]
    )

    [result] = sync_lessons(conn, easier)

    lesson = db_lessons.get_lesson(conn, "old")
    [token] = [t for t in lesson.sentences[0].tokens if t.surface == "目標"]
    [item] = lesson.glossary
    assert token.level == item.level == "N4"
    assert item.meaning == "goal" and item.meaning_source == "llm"
    assert result.changes["level"] == 1 and result.changes["glossary"] == 1


def test_a_glossary_word_with_several_readings_keeps_its_own(
    conn: sqlite3.Connection, words: WordList
) -> None:
    lesson = make_lesson(conn, words)
    tokens = furigana.annotate(TEXT, words)
    other = next(t for t in tokens if t.surface == "目標").model_copy(
        update={"reading": "めじるし", "level": "N1"}
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(furigana, "annotate", lambda ja, words: [other, *tokens])
        updated, _ = sync_lesson(lesson, words)
    assert updated.glossary == lesson.glossary


def test_the_rest_of_the_lesson_and_the_learners_work_stay(
    conn: sqlite3.Connection, words: WordList
) -> None:
    before = make_lesson(conn, words)
    db_lessons.save_progress(conn, "old", step="translate", finished=True)
    db_lessons.save_rating(conn, "old", "right")
    feedback = SentenceFeedback(sentence=1, translation="x", verdict="right", comment="Good.")
    db_lessons.save_feedback(conn, "old", [feedback], model="m", prompt="coach@1")
    learner = stored(conn)[1:]
    columns = "lesson_date, source, article_id, part, target_level, created_at"
    row = tuple(conn.execute(f"SELECT {columns} FROM lessons").fetchone())

    list(sync_lessons(conn, words))

    after = db_lessons.get_lesson(conn, "old")
    assert after != before and without_words(after) == without_words(before)
    assert stored(conn)[1:] == learner
    assert tuple(conn.execute(f"SELECT {columns} FROM lessons").fetchone()) == row


def test_a_second_sync_saves_nothing(
    conn: sqlite3.Connection, words: WordList, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_lesson(conn, words)
    list(sync_lessons(conn, words))
    saved: list[str] = []
    monkeypatch.setattr(db_lessons, "update_lesson", lambda conn, lesson: saved.append(lesson.id))

    [result] = sync_lessons(conn, words)

    assert not result.changes and not saved


def test_a_book_is_skipped_and_a_failed_lesson_does_not_stop_the_others(
    conn: sqlite3.Connection, words: WordList
) -> None:
    lesson = make_lesson(conn, words, "a-broken")
    book = Book(level=1, pdf_path="a.pdf", audio_path="a.mp3")
    db_lessons.save_lesson(
        conn, lesson.model_copy(update={"id": "book", "book": book, "sentences": []})
    )
    make_lesson(conn, words, "z-good")
    conn.execute("UPDATE lessons SET data = '{}' WHERE id = 'a-broken'")

    results = {r.lesson_id: r for r in sync_lessons(conn, words)}

    assert set(results) == {"a-broken", "z-good"}
    assert results["a-broken"].error and results["z-good"].changes
    [row] = conn.execute("SELECT data FROM lessons WHERE id = 'a-broken'")
    assert row["data"] == "{}"
    assert db_lessons.get_lesson(conn, "z-good").sentences[0].tokens[0].part_of_speech == "noun"


@pytest.fixture
def sync_command(settings: Settings, words: WordList, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the command use the test settings and the test word list."""
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    monkeypatch.setattr(WordList, "load", lambda settings: words)


@pytest.mark.usefixtures("sync_command")
def test_command_with_dry_run_reports_the_changes_but_saves_nothing(
    conn: sqlite3.Connection, words: WordList
) -> None:
    make_lesson(conn, words)
    before = stored(conn)

    result = CliRunner().invoke(cli.app, ["sync", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "part_of_speech" in result.stdout and "Lessons that would change: 1" in result.stdout
    assert stored(conn) == before


@pytest.mark.usefixtures("sync_command")
def test_command_exits_1_if_a_lesson_fails(conn: sqlite3.Connection, words: WordList) -> None:
    make_lesson(conn, words)
    conn.execute("UPDATE lessons SET data = '{}'")
    result = CliRunner().invoke(cli.app, ["sync"])
    assert result.exit_code == 1 and "unchanged: 1" in result.stderr


def test_command_without_word_data_exits_2(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    result = CliRunner().invoke(cli.app, ["sync"])
    assert result.exit_code == 2 and "digest wordlist fetch" in result.stderr
