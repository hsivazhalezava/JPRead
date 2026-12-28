"""Delete a text with its lessons, runs, checkpoints and files (docs/areas/api-data.md)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from digest import db, db_articles, db_lessons
from digest.config import Settings
from digest.models import Lesson, Sentence, Source
from digest.runner import checkpoint_values, connect_checkpoints, run_lock


def delete_text(
    settings: Settings, conn: sqlite3.Connection, lesson_id: str, *, offer_again: bool
) -> None:
    """Delete the text of a lesson and everything made from it: the lessons of all its parts and
    its stopped runs. LLM requests and their cost stay, because the limits count them.

    Without offer_again, a pasted text is erased. The entry of any other text stays, marked as
    used, or the next import would offer it again.

    Args:
        settings: Settings.
        conn: App database connection.
        lesson_id: Any lesson of the text.
        offer_again: Make the text available for new lessons, from its first part.

    Raises:
        LookupError: If there is no such lesson.
        RunLocked: If a lesson is being made.
    """
    with run_lock(settings.data_dir / "run.lock"):
        lesson = db_lessons.get_lesson(conn, lesson_id)
        if lesson is None:
            raise LookupError(f"No lesson {lesson_id}.")
        article_id = lesson.article_id
        source = db_lessons.lesson_source(conn, lesson_id)
        saved = [found for _, found in db_lessons.list_lessons(conn)]
        lessons = [found for found in saved if found.article_id == article_id]
        others = [found for found in saved if found.article_id != article_id]

        run_ids = {found.id for found in lessons}
        files = _files(lessons)
        for row in db.runs_of_source(conn, source):
            values = checkpoint_values(settings, row["id"]) or {}
            # The row has no article until the lesson is ready.
            run_article = row["article_id"] or (values.get("article") or {}).get("id")
            if article_id != run_article:
                continue
            run_ids.add(row["id"])
            sentences = [Sentence.model_validate(s) for s in values.get("sentences", [])]
            files |= _audio_files(sentences)

        # The rows first: if the app stops after them, only unused files are left.
        conn.execute("BEGIN IMMEDIATE")
        try:
            db_lessons.delete_lessons(conn, article_id)
            db.delete_runs(conn, run_ids)
            if offer_again:
                db_articles.offer_again(conn, article_id)
            elif source == Source.PASTE:
                db_articles.erase_article(conn, article_id)
            else:
                db_articles.never_offer_again(conn, article_id)
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise

        _delete_checkpoints(settings, run_ids)
        for file in files - _files(others):
            (settings.data_dir / file).unlink(missing_ok=True)


def _audio_files(sentences: Iterable[Sentence]) -> set[Path]:
    """Generated audio, each with the VOICEVOX query kept beside it."""
    audio = {Path(s.audio_path) for s in sentences if s.audio_path}
    return audio | {path.with_suffix(".json") for path in audio}


def _files(lessons: Iterable[Lesson]) -> set[Path]:
    """Files of lessons, relative to the data directory."""
    files: set[Path] = set()
    for lesson in lessons:
        files |= _audio_files(lesson.sentences)
        if lesson.book is not None:
            files |= {Path(lesson.book.pdf_path), Path(lesson.book.audio_path)}
    return files


def _delete_checkpoints(settings: Settings, run_ids: Iterable[str]) -> None:
    if not settings.checkpoint_path.exists():
        return
    with closing(connect_checkpoints(settings.checkpoint_path)) as conn:
        saver = SqliteSaver(conn)
        for run_id in run_ids:
            saver.delete_thread(run_id)
