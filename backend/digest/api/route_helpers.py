"""Dependencies and helpers of the routes: lookups that answer 404 or 409, and response building."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, Header, HTTPException, Request

from digest import db, db_articles, db_lessons
from digest.api.context import AppContext
from digest.api.jobs import EventLog, run_out
from digest.api.schemas import (
    AudioState,
    BookOut,
    LessonOut,
    RunOut,
    SentenceOut,
    WordIn,
)
from digest.grading.glossary import dictionary_meaning
from digest.grading.tokeniser import katakana_to_hiragana, shown_reading
from digest.models import (
    Book,
    Lesson,
    MeaningSource,
    Progress,
)
from digest.sources import tadoku
from digest.speech.voicevox import Voice


def _ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def _conn(ctx: Annotated[AppContext, Depends(_ctx)]) -> Iterator[sqlite3.Connection]:
    with closing(db.connect(ctx.settings.db_path)) as conn:
        yield conn


Ctx = Annotated[AppContext, Depends(_ctx)]
Conn = Annotated[sqlite3.Connection, Depends(_conn)]


def lesson_out(conn: sqlite3.Connection, lesson: Lesson) -> LessonOut:
    """A lesson as the API sends it.

    Args:
        conn: Database connection.
        lesson: The stored lesson.

    Returns:
        The lesson with file links, progress, rating and coach feedback.
    """
    sentences = [
        SentenceOut(
            **s.model_dump(),
            audio_url=f"/api/audio/{Path(s.audio_path).name}" if s.audio_path else None,
        )
        for s in lesson.sentences
    ]
    book = None
    if lesson.book is not None:
        files = f"/api/lessons/{lesson.id}/book"
        book = BookOut(
            level=lesson.book.level,
            pdf_url=f"{files}.pdf",
            audio_url=f"{files}.mp3",
        )
    changed = {"sentences": sentences, "book": book}
    return LessonOut(
        **{**lesson.model_dump(), **changed},
        source=db_lessons.lesson_source(conn, lesson.id),
        progress=db_lessons.lessons_progress(conn, lesson.id).get(lesson.id, Progress()),
        rating=db_lessons.lesson_rating(conn, lesson.id),
        feedback=db_lessons.lesson_feedback(conn, lesson.id),
    )


def audio_state(lesson: Lesson) -> AudioState:
    """How much of a lesson has audio. A book always has its own narration.

    Args:
        lesson: The lesson.

    Returns:
        Whether all, some or none of its sentences have audio.
    """
    if lesson.book is not None:
        return "all"
    have = [s.audio_path is not None for s in lesson.sentences]
    if not any(have):
        return "none"
    return "all" if all(have) else "some"


def stored_lesson(conn: sqlite3.Connection, lesson_id: str) -> Lesson:
    """A lesson by id.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The lesson.

    Raises:
        HTTPException: 404 if there is no such lesson.
    """
    found = db_lessons.get_lesson(conn, lesson_id)
    if found is None:
        raise HTTPException(404, f"No lesson {lesson_id}.")
    return found


def text_lesson(conn: sqlite3.Connection, lesson_id: str, for_books: str) -> Lesson:
    """A lesson that is not a Tadoku book.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.
        for_books: Why a book is refused.

    Returns:
        The lesson.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book.
    """
    found = stored_lesson(conn, lesson_id)
    if found.book is not None:
        raise HTTPException(409, for_books)
    return found


@dataclass(frozen=True)
class LessonWord:
    """A word of a lesson as the word lists store it."""

    word: str  # dictionary form
    reading: str
    meaning: str | None
    meaning_source: MeaningSource | None
    lesson_id: str


def lesson_word(ctx: AppContext, conn: sqlite3.Connection, body: WordIn) -> LessonWord:
    """A word of a lesson, with its meaning from the lesson's glossary or from JMdict.

    Spelling and reading must both match, because 種 read しゅ is not 種 read たね. Katakana and
    hiragana readings are the same.

    Args:
        ctx: App context.
        conn: Database connection.
        body: The word and its lesson.

    Returns:
        The word.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book, 422 if the lesson
            does not have the word.
    """
    found = text_lesson(conn, body.lesson_id, "A Tadoku book has no word list.")
    wanted = (body.word, katakana_to_hiragana(body.reading))
    item = next(
        (g for g in found.glossary if (g.word, katakana_to_hiragana(g.reading)) == wanted), None
    )
    if item is not None:
        meaning, source = item.meaning, item.meaning_source
    else:
        tokens = (t for s in found.sentences for t in s.tokens)
        if wanted not in {(t.dictionary_form, katakana_to_hiragana(t.reading)) for t in tokens}:
            raise HTTPException(
                422, f"The lesson does not have the word {body.word} ({body.reading})."
            )
        meaning, source = dictionary_meaning(ctx.settings.downloads_dir, *wanted)
    return LessonWord(body.word, shown_reading(*wanted), meaning, source, found.id)


def run_row(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    """A stored run by id.

    Args:
        conn: Database connection.
        run_id: Run id.

    Returns:
        Its row in runs.

    Raises:
        HTTPException: 404 if there is no such run.
    """
    row = db.get_run(conn, run_id)
    if row is None:
        raise HTTPException(404, f"No run {run_id}.")
    return row


def available_voices(ctx: AppContext, speaker: int) -> list[Voice]:
    """The voices VOICEVOX offers.

    Args:
        ctx: App context.
        speaker: VOICEVOX style id to open the engine with.

    Returns:
        The voices.

    Raises:
        SpeechUnavailable: If VOICEVOX does not answer.
    """
    with closing(ctx.speech(speaker)) as engine:
        return engine.voices()


def current_speaker(ctx: AppContext, conn: sqlite3.Connection) -> int:
    """The voice chosen in the app, or else the one in config.yaml.

    Args:
        ctx: App context.
        conn: Database connection.

    Returns:
        VOICEVOX style id.
    """
    return db.voice_speaker(conn, ctx.settings.voicevox_speaker)


def book_lesson(conn: sqlite3.Connection, lesson_id: str) -> tuple[Lesson, Book]:
    """A lesson that is a Tadoku book.

    Args:
        conn: Database connection.
        lesson_id: Lesson id.

    Returns:
        The lesson and its book.

    Raises:
        HTTPException: 404 if there is no such lesson, or it is not a book.
    """
    found = db_lessons.get_lesson(conn, lesson_id)
    if found is None or found.book is None:
        raise HTTPException(404, f"No book lesson {lesson_id}.")
    return found, found.book


def book_file(
    ctx: AppContext,
    conn: sqlite3.Connection,
    lesson: Lesson,
    stored_path: str,
    asset: Literal["pdf", "audio"],
) -> Path:
    """A file of a book. If it was deleted, it is downloaded again from the address stored with
    the book.

    Args:
        ctx: App context.
        conn: Database connection.
        lesson: The book's lesson.
        stored_path: Path of the file in the data directory.
        asset: Which file it is.

    Returns:
        Path of the file.

    Raises:
        HTTPException: 502 if the file is missing and cannot be downloaded.
    """
    path = ctx.settings.data_dir / stored_path
    if not path.is_file():
        article = db_articles.get_article(conn, lesson.article_id)
        try:
            tadoku.fetch_file(article.asset_urls[asset], path, ctx.settings.user_agent)
        except tadoku.SourceError as e:
            raise HTTPException(502, f"The file is missing and cannot be downloaded: {e}") from None
    return path


@dataclass
class EventStream:
    """The events of a run that a client still needs."""

    events: EventLog | None  # None for a run this server did not start
    start: int  # first event to send
    stored: RunOut | None  # the stored run, when there is no event log. Its status is the event id


def event_stream(
    run_id: str,
    ctx: Ctx,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> EventStream:
    """Decided before the stream starts: 404 for an unknown run, and 204 for a client that
    reconnects after it has had every event. 204 is how a server tells a browser's EventSource
    to stop reconnecting.

    The client may have the id of an event from before a server restart. It then still gets the
    run's current status, so it learns that the run was interrupted.

    Args:
        run_id: Run id.
        ctx: App context.
        last_event_id: The last event the client has.

    Returns:
        The events to send.

    Raises:
        HTTPException: 404 for an unknown run, 204 if there is nothing left to send.
    """
    seen = int(last_event_id) + 1 if last_event_id and last_event_id.isdigit() else 0
    events = ctx.manager.event_log(run_id)
    if events is not None:
        if seen > len(events.events):  # the run was resumed after the restart: a new log
            seen = 0
        if events.done and seen >= len(events.events):
            raise HTTPException(204)
        return EventStream(events, seen, None)
    # Its own connection: a dependency's would stay open for as long as the stream.
    with closing(db.connect(ctx.settings.db_path)) as conn:
        stored = run_out(ctx.settings, conn, run_row(conn, run_id), ctx.manager)
    if last_event_id == stored.status:
        raise HTTPException(204)  # this status was sent before
    return EventStream(None, 0, stored)
