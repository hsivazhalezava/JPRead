"""Lessons with their progress, rating and feedback, saved words, known words and known
grammar."""

from __future__ import annotations

import sqlite3

from digest.db import utcnow
from digest.models import (
    KnownGrammar,
    KnownWord,
    Lesson,
    LessonStep,
    Progress,
    Rating,
    SavedWord,
    SentenceFeedback,
)

# --- lessons -----------------------------------------------------------------------------------


def save_lesson(conn: sqlite3.Connection, lesson: Lesson) -> None:
    """Insert a lesson or replace its stored content.

    Args:
        conn: Database connection.
        lesson: Lesson to store.

    Raises:
        LookupError: If the lesson's article is not in the database. Nothing is stored then.
    """
    cursor = conn.execute(
        """
        INSERT INTO lessons (id, lesson_date, source, article_id, part, target_level, data,
                             created_at)
        SELECT ?, ?, source, id, ?, ?, ?, ? FROM articles WHERE id = ?
        ON CONFLICT (id) DO UPDATE SET
            data = excluded.data, lesson_date = excluded.lesson_date
        """,
        (
            lesson.id,
            lesson.lesson_date.isoformat(),
            lesson.part,
            lesson.target_level or "",  # the column is NOT NULL; a book has no target
            lesson.model_dump_json(),
            utcnow(),
            lesson.article_id,
        ),
    )
    # The source column comes from the article row, so without it nothing is inserted.
    if cursor.rowcount == 0:
        raise LookupError(f"Lesson {lesson.id}: article {lesson.article_id} is not stored.")


def get_lesson(conn: sqlite3.Connection, lesson_id: str) -> Lesson | None:
    """Load a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id, which is the id of its run.

    Returns:
        The lesson, or None if there is no such id.
    """
    row = conn.execute("SELECT data FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    return Lesson.model_validate_json(row["data"]) if row else None


def list_lessons(
    conn: sqlite3.Connection, *, source: str | None = None, level: str | None = None
) -> list[tuple[str, Lesson]]:
    """Saved lessons, newest first.

    Args:
        conn: Database connection.
        source: Only lessons from this source.
        level: Only lessons with this target level.

    Returns:
        (source, lesson) pairs.
    """
    rows = conn.execute(
        """
        SELECT source, data FROM lessons
        WHERE (:source IS NULL OR source = :source) AND (:level IS NULL OR target_level = :level)
        ORDER BY lesson_date DESC, created_at DESC
        """,
        {"source": source, "level": level},
    ).fetchall()
    return [(r["source"], Lesson.model_validate_json(r["data"])) for r in rows]


def lesson_source(conn: sqlite3.Connection, lesson_id: str) -> str | None:
    """Source of a saved lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The source name, or None if there is no such lesson.
    """
    row = conn.execute("SELECT source FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    return row["source"] if row else None


def save_progress(
    conn: sqlite3.Connection, lesson_id: str, *, step: LessonStep | None, finished: bool
) -> None:
    """Record that the learner worked on a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        step: The step that is open. None keeps the stored one.
        finished: Whether the lesson is done. False never takes that back.
    """
    now = utcnow()
    conn.execute(
        """
        INSERT INTO lesson_progress (lesson_id, last_step, started_at, finished_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (lesson_id) DO UPDATE SET
            last_step = COALESCE(excluded.last_step, last_step),
            finished_at = COALESCE(finished_at, excluded.finished_at)
        """,
        (lesson_id, step, now, now if finished else None),
    )


def lessons_progress(conn: sqlite3.Connection, lesson_id: str | None = None) -> dict[str, Progress]:
    """Progress of the lessons that were started.

    Args:
        conn: Database connection.
        lesson_id: Only this lesson.

    Returns:
        Progress by lesson id. New lessons are absent.
    """
    rows = conn.execute(
        "SELECT * FROM lesson_progress WHERE :id IS NULL OR lesson_id = :id", {"id": lesson_id}
    ).fetchall()
    return {
        r["lesson_id"]: Progress(
            status="done" if r["finished_at"] else "started", last_step=r["last_step"]
        )
        for r in rows
    }


def save_rating(conn: sqlite3.Connection, lesson_id: str, rating: Rating) -> None:
    """Store the learner's rating of a lesson, replacing an earlier one.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        rating: The rating.
    """
    conn.execute(
        """
        INSERT INTO lesson_ratings (lesson_id, rating, rated_at) VALUES (?, ?, ?)
        ON CONFLICT (lesson_id) DO UPDATE SET
            rating = excluded.rating, rated_at = excluded.rated_at
        """,
        (lesson_id, rating, utcnow()),
    )


def lesson_rating(conn: sqlite3.Connection, lesson_id: str) -> Rating | None:
    """The learner's rating of a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The rating, or None if the lesson was not rated.
    """
    row = conn.execute(
        "SELECT rating FROM lesson_ratings WHERE lesson_id = ?", (lesson_id,)
    ).fetchone()
    return row["rating"] if row else None


def save_feedback(
    conn: sqlite3.Connection,
    lesson_id: str,
    feedback: list[SentenceFeedback],
    *,
    model: str,
    prompt: str,
) -> None:
    """Store the coach's feedback, replacing earlier feedback on the same sentences.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        feedback: Feedback per sentence.
        model: Model that gave it.
        prompt: Name and version of the prompt.
    """
    now = utcnow()
    conn.executemany(
        """
        INSERT OR REPLACE INTO coach_feedback
            (lesson_id, sentence, translation, verdict, comment, model, prompt, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (lesson_id, f.sentence, f.translation, f.verdict, f.comment, model, prompt, now)
            for f in feedback
        ],
    )


def lesson_feedback(conn: sqlite3.Connection, lesson_id: str) -> list[SentenceFeedback]:
    """The stored feedback on a lesson.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The last feedback on each sentence that has one, by sentence number.
    """
    rows = conn.execute(
        "SELECT sentence, translation, verdict, comment FROM coach_feedback "
        "WHERE lesson_id = ? ORDER BY sentence",
        (lesson_id,),
    ).fetchall()
    return [SentenceFeedback.model_validate(dict(r)) for r in rows]


def latest_lesson_for_date(conn: sqlite3.Connection, lesson_date: str) -> Lesson | None:
    """The most recently created lesson for a date.

    Args:
        conn: Database connection.
        lesson_date: ISO date.

    Returns:
        The lesson, or None if there is none for that date.
    """
    row = conn.execute(
        "SELECT data FROM lessons WHERE lesson_date = ? ORDER BY created_at DESC LIMIT 1",
        (lesson_date,),
    ).fetchone()
    return Lesson.model_validate_json(row["data"]) if row else None


# --- saved words -------------------------------------------------------------------------------

_SAVED_WORDS = """
    SELECT w.*, json_extract(l.data, '$.title') AS lesson_title
    FROM saved_words w LEFT JOIN lessons l ON l.id = w.lesson_id
"""


def save_word(
    conn: sqlite3.Connection,
    *,
    word: str,
    reading: str,
    meaning: str | None,
    meaning_source: str | None,
    lesson_id: str,
) -> SavedWord:
    """Add a word to the learner's list. A word that is in it already is left as it is.

    Args:
        conn: Database connection.
        word: Dictionary form.
        reading: Its reading.
        meaning: English meaning.
        meaning_source: Where the meaning came from.
        lesson_id: The lesson it is saved from.

    Returns:
        The stored word.
    """
    conn.execute(
        """
        INSERT INTO saved_words (word, reading, meaning, meaning_source, lesson_id, saved_at)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (word, reading) DO NOTHING
        """,
        (word, reading, meaning, meaning_source, lesson_id, utcnow()),
    )
    row = conn.execute(
        f"{_SAVED_WORDS} WHERE w.word = ? AND w.reading = ?", (word, reading)
    ).fetchone()
    return SavedWord.model_validate(dict(row))


def saved_words(conn: sqlite3.Connection) -> list[SavedWord]:
    """The learner's words, the newest first.

    Args:
        conn: Database connection.

    Returns:
        The words.
    """
    rows = conn.execute(f"{_SAVED_WORDS} ORDER BY w.id DESC").fetchall()
    return [SavedWord.model_validate(dict(r)) for r in rows]


def delete_word(conn: sqlite3.Connection, word_id: int) -> bool:
    """Remove a word from the learner's list.

    Args:
        conn: Database connection.
        word_id: Id of the saved word.

    Returns:
        False if there is no such word.
    """
    return conn.execute("DELETE FROM saved_words WHERE id = ?", (word_id,)).rowcount > 0


# --- known words -------------------------------------------------------------------------------

_KNOWN_WORDS = """
    SELECT w.*, json_extract(l.data, '$.title') AS lesson_title
    FROM known_words w LEFT JOIN lessons l ON l.id = w.lesson_id
"""


def add_known_word(
    conn: sqlite3.Connection,
    *,
    word: str,
    reading: str,
    meaning: str | None,
    meaning_source: str | None,
    lesson_id: str,
) -> KnownWord:
    """Add a word the learner knows. One that is in the list already is left as it is.

    Args:
        conn: Database connection.
        word: Dictionary form.
        reading: Its reading.
        meaning: English meaning.
        meaning_source: Where the meaning came from.
        lesson_id: The lesson it is marked in.

    Returns:
        The stored word.
    """
    conn.execute(
        """
        INSERT INTO known_words (word, reading, meaning, meaning_source, lesson_id, known_at)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (word, reading) DO NOTHING
        """,
        (word, reading, meaning, meaning_source, lesson_id, utcnow()),
    )
    row = conn.execute(
        f"{_KNOWN_WORDS} WHERE w.word = ? AND w.reading = ?", (word, reading)
    ).fetchone()
    return KnownWord.model_validate(dict(row))


def known_words(conn: sqlite3.Connection) -> list[KnownWord]:
    """The words the learner knows, the newest first.

    Args:
        conn: Database connection.

    Returns:
        The words.
    """
    rows = conn.execute(f"{_KNOWN_WORDS} ORDER BY w.id DESC").fetchall()
    return [KnownWord.model_validate(dict(r)) for r in rows]


def delete_known_word(conn: sqlite3.Connection, word_id: int) -> bool:
    """Remove a word from the ones the learner knows.

    Args:
        conn: Database connection.
        word_id: Id of the known word.

    Returns:
        False if there is no such word.
    """
    return conn.execute("DELETE FROM known_words WHERE id = ?", (word_id,)).rowcount > 0


# --- known grammar -----------------------------------------------------------------------------

_KNOWN_GRAMMAR = """
    SELECT g.*, json_extract(l.data, '$.title') AS lesson_title
    FROM known_grammar g LEFT JOIN lessons l ON l.id = g.lesson_id
"""


def add_known_grammar(conn: sqlite3.Connection, pattern: str, lesson_id: str) -> KnownGrammar:
    """Add a pattern the learner knows. One that is in the list already is left as it is.

    Args:
        conn: Database connection.
        pattern: Grammar pattern, as the note has it.
        lesson_id: The lesson of the note.

    Returns:
        The stored pattern.
    """
    conn.execute(
        """
        INSERT INTO known_grammar (pattern, lesson_id, known_at)
        VALUES (?, ?, ?) ON CONFLICT (pattern) DO NOTHING
        """,
        (pattern, lesson_id, utcnow()),
    )
    row = conn.execute(f"{_KNOWN_GRAMMAR} WHERE g.pattern = ?", (pattern,)).fetchone()
    return KnownGrammar.model_validate(dict(row))


def known_grammar(conn: sqlite3.Connection) -> list[KnownGrammar]:
    """The patterns the learner knows, the newest first.

    Args:
        conn: Database connection.

    Returns:
        The patterns.
    """
    rows = conn.execute(f"{_KNOWN_GRAMMAR} ORDER BY g.id DESC").fetchall()
    return [KnownGrammar.model_validate(dict(r)) for r in rows]


def delete_known_grammar(conn: sqlite3.Connection, grammar_id: int) -> bool:
    """Remove a pattern from the ones the learner knows.

    Args:
        conn: Database connection.
        grammar_id: Id of the pattern.

    Returns:
        False if there is no such pattern.
    """
    return conn.execute("DELETE FROM known_grammar WHERE id = ?", (grammar_id,)).rowcount > 0


# --- undo --------------------------------------------------------------------------------------

_LIST_TABLES = {
    SavedWord: "saved_words",
    KnownWord: "known_words",
    KnownGrammar: "known_grammar",
}


def undo_removal(conn: sqlite3.Connection, entry: SavedWord | KnownWord | KnownGrammar) -> None:
    """Put an entry back into the list it was removed from, as it was. Its lesson may be gone. If it
    has been added again since, nothing changes.

    Args:
        conn: Database connection.
        entry: The removed entry. Its type says which list it belongs to.
    """
    fields = entry.model_dump(exclude={"lesson_title"})
    values = ", ".join(
        "(SELECT id FROM lessons WHERE id = :lesson_id)" if name == "lesson_id" else f":{name}"
        for name in fields
    )
    conn.execute(
        f"INSERT INTO {_LIST_TABLES[type(entry)]} ({', '.join(fields)}) VALUES ({values}) "
        "ON CONFLICT DO NOTHING",
        fields,
    )
