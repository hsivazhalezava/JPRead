"""Lessons with their progress, rating and feedback, saved words, known words and known
grammar."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from typing import NamedTuple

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


def update_lesson(conn: sqlite3.Connection, lesson: Lesson) -> bool:
    """Replace the content of a saved lesson. Unlike save_lesson, it does not bring back a lesson
    that was deleted in the meantime.

    Args:
        conn: Database connection.
        lesson: The changed lesson.

    Returns:
        False if the lesson does not exist any more.
    """
    cursor = conn.execute(
        "UPDATE lessons SET data = ? WHERE id = ?", (lesson.model_dump_json(), lesson.id)
    )
    return cursor.rowcount > 0


def delete_lessons(conn: sqlite3.Connection, lesson_ids: Iterable[str]) -> None:
    """Delete lessons, with their progress, rating and coach feedback. Saved words,
    known words and known grammar stay, without a lesson.

    Args:
        conn: Database connection.
        lesson_ids: Lesson ids.
    """
    ids = [(lesson_id,) for lesson_id in lesson_ids]
    for table in ("lesson_progress", "lesson_ratings", "coach_feedback"):
        conn.executemany(f"DELETE FROM {table} WHERE lesson_id = ?", ids)
    conn.executemany("DELETE FROM lessons WHERE id = ?", ids)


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


def lesson_ids(conn: sqlite3.Connection) -> list[str]:
    """Ids of all saved lessons.

    Args:
        conn: Database connection.

    Returns:
        The ids, oldest lesson first.
    """
    rows = conn.execute("SELECT id FROM lessons ORDER BY created_at, id").fetchall()
    return [r["id"] for r in rows]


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


def newer_lessons(conn: sqlite3.Connection, lesson_id: str | None = None) -> dict[str, str]:
    """The outdated lessons, each with the newest lesson made after it from the same part of the
    same text.

    Args:
        conn: Database connection.
        lesson_id: Only this lesson.

    Returns:
        Id of the newest version by id of the outdated lesson. Lessons that are not outdated are
        absent.
    """
    # created_at has whole seconds, so rowid decides between lessons of the same second.
    only = "WHERE old.id = :id" if lesson_id else ""
    rows = conn.execute(
        f"""
        SELECT old.id AS old_id, newer.id AS newer_id FROM lessons old JOIN lessons newer
            ON newer.article_id = old.article_id AND newer.part = old.part
            AND (newer.created_at, newer.rowid) > (old.created_at, old.rowid)
        {only}
        ORDER BY newer.created_at, newer.rowid
        """,
        {"id": lesson_id},
    ).fetchall()
    # The last row of a lesson has its newest version.
    return {r["old_id"]: r["newer_id"] for r in rows}


def newer_lesson(conn: sqlite3.Connection, lesson_id: str) -> str | None:
    """The lesson that replaced this one, as in newer_lessons.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        Its id, or None if this lesson is not outdated.
    """
    return newer_lessons(conn, lesson_id).get(lesson_id)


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


# --- saved words, known words and known grammar ------------------------------------------------

type ListEntry = SavedWord | KnownWord | KnownGrammar


class _ListTable(NamedTuple):
    name: str
    key: tuple[str, ...]  # the unique columns
    added: str  # column with the time an entry was added


_LISTS: dict[type[ListEntry], _ListTable] = {
    SavedWord: _ListTable("saved_words", ("word", "reading"), "saved_at"),
    KnownWord: _ListTable("known_words", ("word", "reading"), "known_at"),
    KnownGrammar: _ListTable("known_grammar", ("pattern",), "known_at"),
}


def _select(table: _ListTable) -> str:
    return (
        "SELECT e.*, json_extract(l.data, '$.title') AS lesson_title "
        f"FROM {table.name} e LEFT JOIN lessons l ON l.id = e.lesson_id"
    )


def add_entry[E: ListEntry](conn: sqlite3.Connection, kind: type[E], **values: str | None) -> E:
    """Add an entry to one of the learner's lists. One that is in it already is left as it is.

    Args:
        conn: Database connection.
        kind: Model of the entry, which says which list it is.
        **values: Its columns, without the id and the time.

    Returns:
        The stored entry.
    """
    table = _LISTS[kind]
    columns = values | {table.added: utcnow()}
    conn.execute(
        f"INSERT INTO {table.name} ({', '.join(columns)}) "
        f"VALUES ({', '.join(f':{name}' for name in columns)}) "
        f"ON CONFLICT ({', '.join(table.key)}) DO NOTHING",
        columns,
    )
    same = " AND ".join(f"e.{name} = :{name}" for name in table.key)
    row = conn.execute(f"{_select(table)} WHERE {same}", values).fetchone()
    return kind.model_validate(dict(row))


def entries[E: ListEntry](conn: sqlite3.Connection, kind: type[E]) -> list[E]:
    """One of the learner's lists, the newest first.

    Args:
        conn: Database connection.
        kind: Model of its entries.

    Returns:
        The entries.
    """
    rows = conn.execute(f"{_select(_LISTS[kind])} ORDER BY e.id DESC").fetchall()
    return [kind.model_validate(dict(r)) for r in rows]


def delete_entry(conn: sqlite3.Connection, kind: type[ListEntry], entry_id: int) -> bool:
    """Remove an entry from one of the learner's lists.

    Args:
        conn: Database connection.
        kind: Model of the entry.
        entry_id: Its id.

    Returns:
        False if there is no such entry.
    """
    sql = f"DELETE FROM {_LISTS[kind].name} WHERE id = ?"
    return conn.execute(sql, (entry_id,)).rowcount > 0


def undo_removal(conn: sqlite3.Connection, entry: ListEntry) -> None:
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
        f"INSERT INTO {_LISTS[type(entry)].name} ({', '.join(fields)}) VALUES ({values}) "
        "ON CONFLICT DO NOTHING",
        fields,
    )
