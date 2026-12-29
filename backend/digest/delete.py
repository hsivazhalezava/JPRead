"""Delete a lesson, or its whole text, with its runs, checkpoints and files
(docs/areas/api-data.md)."""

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


def delete_lesson(
    settings: Settings, conn: sqlite3.Connection, lesson_id: str, *, offer_again: bool
) -> None:
    """Delete a lesson and everything made with it. LLM requests and their cost stay, because the
    limits count them.

    If the same part has another version (a remake, or the lesson it was started from), only this
    lesson goes, with the unfinished remakes started from it. The text stays used, and offer_again
    has no effect.

    Otherwise the whole text goes: the lessons of all its parts and its stopped runs. Without
    offer_again, a pasted text is erased then. The entry of any other text stays, marked as used, or
    the next import would offer it again.

    Args:
        settings: Settings.
        conn: App database connection.
        lesson_id: The lesson.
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
        of_text = [found for found in saved if found.article_id == article_id]
        whole_text = all(found.part != lesson.part or found.id == lesson_id for found in of_text)
        lessons = of_text if whole_text else [lesson]

        lesson_ids = {found.id for found in lessons}
        run_ids = lesson_ids | db.unfinished_remakes(conn, lesson_ids)
        if whole_text:
            run_ids |= _runs_of_text(settings, conn, source, article_id)
        files = _files(lessons)
        for run_id in run_ids:
            values = checkpoint_values(settings, run_id) or {}
            files |= _audio_files(Sentence.model_validate(s) for s in values.get("sentences", []))

        # The rows first: if the app stops after them, only unused files are left.
        conn.execute("BEGIN IMMEDIATE")
        try:
            db_lessons.delete_lessons(conn, lesson_ids)
            db.delete_runs(conn, run_ids)
            if whole_text:
                _update_catalog(conn, article_id, source, offer_again=offer_again)
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise

        _delete_checkpoints(settings, run_ids)
        for file in files - _files(found for found in saved if found.id not in lesson_ids):
            (settings.data_dir / file).unlink(missing_ok=True)


def _runs_of_text(
    settings: Settings, conn: sqlite3.Connection, source: str, article_id: str
) -> set[str]:
    """Every run of a text, whatever its status."""
    run_ids = set()
    for row in db.runs_of_source(conn, source):
        # The row has no article until the lesson is ready.
        run_article = row["article_id"]
        if run_article is None:
            values = checkpoint_values(settings, row["id"]) or {}
            run_article = (values.get("article") or {}).get("id")
        if run_article == article_id:
            run_ids.add(row["id"])
    return run_ids


def _update_catalog(
    conn: sqlite3.Connection, article_id: str, source: str, *, offer_again: bool
) -> None:
    if offer_again:
        db_articles.offer_again(conn, article_id)
    elif source == Source.PASTE:
        db_articles.erase_article(conn, article_id)
    else:
        db_articles.never_offer_again(conn, article_id)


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
