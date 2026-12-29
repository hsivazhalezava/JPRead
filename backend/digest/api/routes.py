"""HTTP routes under /api (docs/areas/api-data.md). Handlers are synchronous (D10); FastAPI runs
them in its thread pool, and each request gets its own database connection.

The \\f in a docstring ends the part shown in the API docs.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent

from digest import db, db_articles, db_lessons, delete
from digest.api.jobs import article_failed, run_of_day, run_out, unfinished_runs
from digest.api.route_helpers import (
    Conn,
    Ctx,
    EventStream,
    audio_state,
    available_voices,
    book_file,
    book_lesson,
    current_speaker,
    event_stream,
    lesson_out,
    lesson_word,
    run_row,
    stored_lesson,
    text_lesson,
)
from digest.api.schemas import (
    ArticleOut,
    BudgetOut,
    CoachRequest,
    KnownGrammarIn,
    KnownNote,
    LessonOut,
    LessonSummary,
    LLMCallOut,
    MakingOf,
    MeaningOut,
    NextPasted,
    PastedOut,
    PasteIn,
    ProgressIn,
    RatingIn,
    RemakeOptions,
    RemakeProfile,
    RunEvent,
    RunOut,
    RunRequest,
    RunStarted,
    SettingsIn,
    SettingsOut,
    SpendingOut,
    StatusOut,
    TodayOut,
    UnfinishedRun,
    VoiceOut,
    WordIn,
)
from digest.coach import coach_lesson
from digest.config import RUN_STEPS, STEPS, ConfigError, Level, Profile
from digest.export import words_csv
from digest.grading.glossary import dictionary_meaning
from digest.grading.grammar import same_pattern
from digest.grading.jmdict import WordDataMissing
from digest.grading.levels import LENGTH_BANDS
from digest.graph.history import call_drafts, draft_records, next_node, validated
from digest.graph.nodes.speech import regenerate_audio
from digest.llm.budget import Budget, next_reset
from digest.llm.errors import Blocked, LimitReached, LLMError, Transient
from digest.models import (
    DEFAULT_SOURCE,
    Article,
    Exclusion,
    KnownGrammar,
    KnownWord,
    Progress,
    Rating,
    RunStatus,
    SavedWord,
    SentenceFeedback,
)
from digest.runner import (
    RemakeError,
    RunLocked,
    check_remake,
    checkpoint_values,
    settings_for_new_run,
)
from digest.sources import paste
from digest.speech.voicevox import SpeechUnavailable
from digest.tracing import TraceHandle

router = APIRouter()


# Values of the learner_rating score in Langfuse.
RATING_SCORES: dict[Rating, float] = {"too_easy": -1.0, "right": 0.0, "too_hard": 1.0}


_AUDIO_NAME = re.compile(r"^[0-9a-f]{32}\.wav$")


# --- status and settings -------------------------------------------------------------------


@router.get("/status")
def status(ctx: Ctx) -> StatusOut:
    """What the app needs before it can make lessons.
    \f

    Args:
        ctx: App context.

    Returns:
        The status.
    """
    try:
        ctx.settings.require_llm()
        llm_error = None
    except ConfigError as e:
        llm_error = str(e)
    return StatusOut(
        setup=ctx.setup.out(),
        llm_ready=llm_error is None,
        llm_error=llm_error,
        profile=ctx.settings.profile,
        tracing=ctx.settings.langfuse_enabled,
        schedule=ctx.settings.schedule,
    )


@router.get("/settings")
def get_settings(ctx: Ctx, conn: Conn) -> SettingsOut:
    """Level, voice (with the voices to choose from), today's remaining LLM requests and what this
    month's cost.
    \f

    Args:
        ctx: App context.
        conn: Database connection.

    Returns:
        The settings.
    """
    s = ctx.settings
    speaker = current_speaker(ctx, conn)
    try:
        available = available_voices(ctx, speaker)
    except SpeechUnavailable:
        available = []
    credit = next((v.credit for v in available if v.speaker == speaker), None)
    budget = Budget(conn, s)
    usage = []
    for model in s.limits:
        u = budget.usage(model)
        steps = [name for name in STEPS if s.step(name).spec.model == model]
        usage.append(
            BudgetOut(model=model, steps=steps, used=u.used, limit=u.limit, remaining=u.remaining)
        )
    spending = budget.spending()
    return SettingsOut(
        level=db.target_level(conn, s.default_level),
        levels=list(LENGTH_BANDS),
        default_level=s.default_level,
        voice=VoiceOut(speaker=speaker, credit=credit, available=available),
        exclude=db.content_exclusions(conn, s.content_exclude),
        exclude_options=list(get_args(Exclusion)),
        profile=s.profile,
        budget=usage,
        budget_resets_at=next_reset(datetime.now(UTC)),
        spending=SpendingOut(
            spent=spending.spent,
            limit=spending.limit,
            resets_at=spending.resets_at,
        ),
        schedule=s.schedule,
    )


@router.put("/settings")
def put_settings(body: SettingsIn, ctx: Ctx, conn: Conn) -> SettingsOut:
    """Change the level, the voice, the topics left out of lessons or the monthly spending limit.
    Changes apply to runs and audio made from now on, the limit from the next LLM request.

    A voice is checked against VOICEVOX first: 503 if it does not answer, 422 if it has no such
    voice. Nothing is changed then.
    \f

    Args:
        body: Settings to change.
        ctx: App context.
        conn: Database connection.

    Returns:
        All settings after the change.

    Raises:
        HTTPException: 503 or 422, as above.
    """
    if body.speaker is not None:
        try:
            available = available_voices(ctx, body.speaker)
        except SpeechUnavailable as e:
            raise HTTPException(
                503, f"VOICEVOX does not answer, so the voice is unchanged: {e}"
            ) from None
        if body.speaker not in {v.speaker for v in available}:
            raise HTTPException(422, f"VOICEVOX has no voice with style id {body.speaker}.")
        db.set_setting(conn, "speaker", body.speaker)
    if body.level is not None:
        db.set_setting(conn, "level", body.level)
    if body.exclude is not None:
        db.set_setting(conn, "exclude", body.exclude)
    if body.monthly_eur is not None:
        db.set_setting(conn, "monthly_eur", body.monthly_eur)
    return get_settings(ctx, conn)


# --- lessons -------------------------------------------------------------------------------


@router.get("/lessons/today")
def today(ctx: Ctx, conn: Conn) -> TodayOut:
    """Today's lesson, and the run being made now or else the latest run for today.
    \f

    Args:
        ctx: App context.
        conn: Database connection.

    Returns:
        The lesson and the run, each None if there is none.
    """
    day = ctx.today()
    lesson = db_lessons.latest_lesson_for_date(conn, day.isoformat())
    # A run resumed from an earlier day gets today's date only once its word list is loaded.
    active = ctx.manager.active
    row = db.get_run(conn, active) if active else None
    run = (
        run_out(ctx.settings, conn, row, ctx.manager)
        if row
        else run_of_day(ctx.settings, conn, day, ctx.manager)
    )
    return TodayOut(
        date=day,
        lesson=lesson_out(conn, lesson) if lesson else None,
        run=run,
    )


@router.get("/lessons")
def lessons(
    conn: Conn, source: str | None = None, level: Level | None = None
) -> list[LessonSummary]:
    """Saved lessons, newest first.
    \f

    Args:
        conn: Database connection.
        source: Only lessons from this source.
        level: Only lessons with this target level.

    Returns:
        One summary per lesson.
    """
    progress = db_lessons.lessons_progress(conn)
    newer = db_lessons.newer_lessons(conn)
    remakes = db.remake_ids(conn)
    return [
        LessonSummary(
            **lesson.model_dump(include=set(LessonSummary.model_fields)),
            source=src,
            book_level=lesson.book.level if lesson.book else None,
            audio=audio_state(lesson),
            status=progress.get(lesson.id, Progress()).status,
            is_remake=lesson.id in remakes,
            newer_id=newer.get(lesson.id),
        )
        for src, lesson in db_lessons.list_lessons(conn, source=source, level=level)
    ]


@router.get("/lessons/{lesson_id}")
def lesson(lesson_id: str, conn: Conn) -> LessonOut:
    """One saved lesson.
    \f

    Args:
        lesson_id: Lesson id.
        conn: Database connection.

    Returns:
        The lesson.

    Raises:
        HTTPException: 404 if there is no such lesson.
    """
    return lesson_out(conn, stored_lesson(conn, lesson_id))


# A remake starts after these, because its text is chosen already.
_REMAKE_STEPS = [step for step in RUN_STEPS if step not in ("curator", "content_check")]


@router.get("/lessons/{lesson_id}/remake")
def remake_options(lesson_id: str, ctx: Ctx, conn: Conn) -> RemakeOptions:
    """The levels and profiles a lesson can be remade with, and the models it was made with.
    \f

    Args:
        lesson_id: Lesson id.
        ctx: App context.
        conn: Database connection.

    Returns:
        The options.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 if it cannot be remade.
    """
    stored_lesson(conn, lesson_id)
    try:
        lesson = check_remake(ctx.settings, conn, lesson_id)
    except RemakeError as e:
        raise HTTPException(409, str(e)) from None

    def of_remake(models: dict[str, str]) -> dict[str, str]:
        return {step: models[step] for step in _REMAKE_STEPS if step in models}

    profiles = []
    for profile in Profile:
        models, error = {}, None
        try:
            settings = ctx.settings.with_profile(profile)
            models = of_remake(settings_for_new_run(settings, conn).run_models())
            settings.require_llm()
        except ConfigError as e:
            error = str(e)
        profiles.append(RemakeProfile(profile=profile, models=models, error=error))
    return RemakeOptions(
        level=lesson.target_level,
        levels=list(LENGTH_BANDS),
        made_with_profile=run_row(conn, lesson_id)["mode"],
        made_with=of_remake(db.run_models(conn, lesson_id) or {}),
        profile=ctx.settings.profile,
        profiles=profiles,
    )


@router.delete("/lessons/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: str, ctx: Ctx, conn: Conn, offer_again: bool = False) -> None:
    """Delete a lesson. Saved and known words and grammar stay.

    If the same part has another version, only this one is deleted, with its unfinished remakes, and
    offer_again has no effect. Otherwise the whole text is deleted, with the lessons of all its
    parts and its stopped runs. With offer_again, new lessons can then use the text again, from its
    first part. Without it, the text does not come up again, and a pasted text is erased.
    \f

    Args:
        lesson_id: Lesson id.
        ctx: App context.
        conn: Database connection.
        offer_again: Whether new lessons can use the text.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 while a lesson is being made.
    """
    try:
        delete.delete_lesson(ctx.settings, conn, lesson_id, offer_again=offer_again)
    except LookupError as e:
        raise HTTPException(404, str(e)) from None
    except RunLocked:
        raise HTTPException(
            409, "A lesson is being made. Delete this one when that has ended."
        ) from None


@router.post("/lessons/{lesson_id}/audio")
def generate_audio(lesson_id: str, ctx: Ctx, conn: Conn) -> LessonOut:
    """Generate the audio of every sentence, for a lesson saved while VOICEVOX was down or
    after a reading fix. Audio already made is reused from the cache. The lesson is saved only
    if every sentence gets audio, so a failure never removes audio it had.
    \f

    Args:
        lesson_id: Lesson id.
        ctx: App context.
        conn: Database connection.

    Returns:
        The lesson with its audio.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book, 503 if some audio
            could not be made.
    """
    found = text_lesson(conn, lesson_id, "A Tadoku book only has its own narration.")
    messages: list[str] = []
    with closing(ctx.speech(current_speaker(ctx, conn))) as engine:
        updated = regenerate_audio(conn, found, engine, ctx.settings.data_dir, messages.append)
    if updated is None:
        raise HTTPException(503, "Audio not made. " + " ".join(messages))
    return lesson_out(conn, updated)


@router.put("/lessons/{lesson_id}/progress")
def put_progress(lesson_id: str, body: ProgressIn, conn: Conn) -> Progress:
    """Record the step that is open, or that the lesson is finished.
    \f

    Args:
        lesson_id: Lesson id.
        body: What the learner did.
        conn: Database connection.

    Returns:
        The progress after the change.

    Raises:
        HTTPException: 404 if there is no such lesson.
    """
    stored_lesson(conn, lesson_id)
    db_lessons.save_progress(conn, lesson_id, step=body.step, finished=body.finished)
    return db_lessons.lessons_progress(conn, lesson_id)[lesson_id]


@router.post("/lessons/{lesson_id}/rating")
def rate_lesson(lesson_id: str, body: RatingIn, ctx: Ctx, conn: Conn) -> RatingIn:
    """Store how hard the lesson was. Development data: it changes neither the lessons nor the
    level.
    \f

    Args:
        lesson_id: Lesson id.
        body: The rating.
        ctx: App context.
        conn: Database connection.

    Returns:
        The stored rating.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book.
    """
    found = text_lesson(conn, lesson_id, "A Tadoku book was not made by the app, so not rated.")
    db_lessons.save_rating(conn, lesson_id, body.rating)
    ctx.tracer.score(
        TraceHandle(found.trace_id, None, None),
        "learner_rating",
        RATING_SCORES[body.rating],
        comment=body.rating,
        score_id=f"{lesson_id}-learner_rating",
    )
    return body


@router.post("/lessons/{lesson_id}/coach_feedback")
def coach_feedback(
    lesson_id: str, body: CoachRequest, ctx: Ctx, conn: Conn
) -> list[SentenceFeedback]:
    """Feedback on the meaning of one or more translations, in one LLM call. The translations
    are stored with it.
    \f

    Args:
        lesson_id: Lesson id.
        body: The translations.
        ctx: App context.
        conn: Database connection.

    Returns:
        All feedback stored for the lesson, also from earlier requests.

    Raises:
        HTTPException: 404 if there is no such lesson. 409 for a Tadoku book, or if the LLM is
            not configured. 422 for a sentence the lesson does not have, or if the guardrail
            stopped the call (llm/guard.py). 429 when today's requests or this month's money are
            used up, 503 if the model is busy, 502 if its answer cannot be used.
    """
    found = text_lesson(conn, lesson_id, "A Tadoku book is not translated.")
    translations = {t.sentence: t.translation.strip() for t in body.translations}
    if unknown := translations.keys() - {s.index for s in found.sentences}:
        raise HTTPException(422, f"The lesson has no sentence {min(unknown)}.")
    try:
        ctx.settings.require_llm()
        with closing(ctx.client(ctx.settings.step("coach").spec)) as client:
            coach_lesson(ctx.settings, conn, found, translations, client=client, tracer=ctx.tracer)
    except ConfigError as e:
        raise HTTPException(409, f"Configuration error: {e}") from None
    except Blocked as e:
        raise HTTPException(422, f"No feedback. {e}") from None
    except LimitReached as e:
        raise HTTPException(429, str(e)) from None
    except Transient as e:
        raise HTTPException(503, f"No feedback this time. {e}") from None
    except LLMError as e:
        raise HTTPException(502, f"No feedback: {type(e).__name__}: {e}") from None
    return db_lessons.lesson_feedback(conn, lesson_id)


@router.get("/lessons/{lesson_id}/book.pdf")
def book_pdf(lesson_id: str, ctx: Ctx, conn: Conn) -> FileResponse:
    """The PDF of a Tadoku lesson, as tadoku.org published it.
    \f

    Args:
        lesson_id: Lesson id.
        ctx: App context.
        conn: Database connection.

    Returns:
        The file.

    Raises:
        HTTPException: 404 if the lesson has no book, 502 if its file was deleted and cannot be
            downloaded again.
    """
    lesson, book = book_lesson(conn, lesson_id)
    path = book_file(ctx, conn, lesson, book.pdf_path, "pdf")
    return FileResponse(path, media_type="application/pdf")


@router.get("/lessons/{lesson_id}/book.mp3")
def book_audio(lesson_id: str, ctx: Ctx, conn: Conn) -> FileResponse:
    """The narration of a Tadoku lesson, as tadoku.org published it.
    \f

    Args:
        lesson_id: Lesson id.
        ctx: App context.
        conn: Database connection.

    Returns:
        The file.

    Raises:
        HTTPException: 404 if the lesson has no book, 502 if its file was deleted and cannot be
            downloaded again.
    """
    lesson, book = book_lesson(conn, lesson_id)
    path = book_file(ctx, conn, lesson, book.audio_path, "audio")
    return FileResponse(path, media_type="audio/mpeg")


@router.get("/audio/{name}")
def audio(name: str, ctx: Ctx) -> FileResponse:
    """A sentence's audio file.
    \f

    Args:
        name: File name, from a sentence's audio_url.
        ctx: App context.

    Returns:
        The WAV file.

    Raises:
        HTTPException: 404 if there is no such file.
    """
    path = ctx.settings.audio_dir / name
    if not _AUDIO_NAME.match(name) or not path.is_file():
        raise HTTPException(404, "No such audio file.")
    return FileResponse(path, media_type="audio/wav")


@router.get("/meanings")
def meaning(
    ctx: Ctx,
    word: Annotated[str, Query(min_length=1, max_length=50)],
    reading: Annotated[str, Query(max_length=100)] = "",
) -> MeaningOut:
    """JMdict meaning of a word in a lesson, by dictionary form. Glossary words have theirs in
    the lesson already.
    \f

    Args:
        ctx: App context.
        word: Dictionary form.
        reading: Its reading.

    Returns:
        The meaning, None if JMdict has none.
    """
    text, source = dictionary_meaning(ctx.settings.downloads_dir, word, reading)
    return MeaningOut(word=word, reading=reading, meaning=text, meaning_source=source)


# --- saved words ---------------------------------------------------------------------------


@router.get("/words")
def words(conn: Conn) -> list[SavedWord]:
    """The learner's saved words, the newest first.
    \f

    Args:
        conn: Database connection.

    Returns:
        The words.
    """
    return db_lessons.entries(conn, SavedWord)


@router.post("/words", status_code=201)
def add_word(body: WordIn, ctx: Ctx, conn: Conn) -> SavedWord:
    """Save a word of a lesson, with its meaning from the lesson's glossary or from JMdict. A
    word that is saved already stays as it is.

    Only words of the lesson are accepted, so that the list, and the CSV made from it, cannot
    hold anything else.
    \f

    Args:
        body: The word.
        ctx: App context.
        conn: Database connection.

    Returns:
        The saved word.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book, 422 if the lesson
            does not have the word.
    """
    return db_lessons.add_entry(conn, SavedWord, **asdict(lesson_word(ctx, conn, body)))


@router.get("/words/export.csv")
def export_words(conn: Conn) -> Response:
    """The saved words as CSV for Anki: word, reading, meaning.
    \f

    Args:
        conn: Database connection.

    Returns:
        The file.
    """
    return Response(
        words_csv(db_lessons.entries(conn, SavedWord)),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="japanese-words.csv"'},
    )


@router.delete("/words/{word_id}", status_code=204)
def remove_word(word_id: int, conn: Conn) -> None:
    """Remove a saved word.
    \f

    Args:
        word_id: Id of the saved word.
        conn: Database connection.

    Raises:
        HTTPException: 404 if there is no such word.
    """
    if not db_lessons.delete_entry(conn, SavedWord, word_id):
        raise HTTPException(404, f"No saved word {word_id}.")


# --- known words ---------------------------------------------------------------------------


@router.get("/known_words")
def known_words(conn: Conn) -> list[KnownWord]:
    """The words the learner knows, the newest first.
    \f

    Args:
        conn: Database connection.

    Returns:
        The words.
    """
    return db_lessons.entries(conn, KnownWord)


@router.post("/known_words", status_code=201)
def add_known_word(body: WordIn, ctx: Ctx, conn: Conn) -> KnownWord:
    """Mark a word of a lesson as known. One that is known already stays as it is. The saved words
    do not change.
    \f

    Args:
        body: The word.
        ctx: App context.
        conn: Database connection.

    Returns:
        The known word.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book, 422 if the lesson
            does not have the word.
    """
    return db_lessons.add_entry(conn, KnownWord, **asdict(lesson_word(ctx, conn, body)))


@router.delete("/known_words/{word_id}", status_code=204)
def remove_known_word(word_id: int, conn: Conn) -> None:
    """Remove a word from the known ones. The saved words do not change.
    \f

    Args:
        word_id: Id of the known word.
        conn: Database connection.

    Raises:
        HTTPException: 404 if there is no such word.
    """
    if not db_lessons.delete_entry(conn, KnownWord, word_id):
        raise HTTPException(404, f"No known word {word_id}.")


# --- known grammar -------------------------------------------------------------------------


@router.get("/known_grammar")
def known_grammar(conn: Conn) -> list[KnownGrammar]:
    """The grammar patterns the learner knows, the newest first.
    \f

    Args:
        conn: Database connection.

    Returns:
        The patterns.
    """
    return db_lessons.entries(conn, KnownGrammar)


@router.post("/known_grammar", status_code=201)
def add_known_grammar(body: KnownGrammarIn, conn: Conn) -> KnownGrammar:
    """Mark the pattern of a grammar note as known. Later lessons do not explain it. If it is
    known already, also in another spelling, the stored one is returned.
    \f

    Args:
        body: The pattern and its lesson.
        conn: Database connection.

    Returns:
        The known pattern.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book, 422 if the lesson
            has no note with the pattern.
    """
    found = text_lesson(conn, body.lesson_id, "A Tadoku book has no grammar notes.")
    if body.pattern not in {n.pattern for n in found.grammar_notes}:
        raise HTTPException(422, f"The lesson has no grammar note on {body.pattern}.")
    known = db_lessons.entries(conn, KnownGrammar)
    same = next((k for k in known if same_pattern(k.pattern, body.pattern)), None)
    return same or db_lessons.add_entry(
        conn, KnownGrammar, pattern=body.pattern, lesson_id=found.id
    )


@router.get("/lessons/{lesson_id}/known_grammar")
def known_notes(lesson_id: str, conn: Conn) -> list[KnownNote]:
    """The grammar notes of a lesson that the learner knows, with the known patterns that match.
    \f

    Args:
        lesson_id: Lesson id.
        conn: Database connection.

    Returns:
        The known notes only.

    Raises:
        HTTPException: 404 if there is no such lesson, 409 for a Tadoku book.
    """
    found = text_lesson(conn, lesson_id, "A Tadoku book has no grammar notes.")
    known = db_lessons.entries(conn, KnownGrammar)
    matches = {
        n.pattern: [k.id for k in known if same_pattern(k.pattern, n.pattern)]
        for n in found.grammar_notes
    }
    return [KnownNote(pattern=pattern, known_ids=ids) for pattern, ids in matches.items() if ids]


@router.delete("/known_grammar/{grammar_id}", status_code=204)
def remove_known_grammar(grammar_id: int, conn: Conn) -> None:
    """Remove a pattern from the known ones.
    \f

    Args:
        grammar_id: Id of the known pattern.
        conn: Database connection.

    Raises:
        HTTPException: 404 if there is no such pattern.
    """
    if not db_lessons.delete_entry(conn, KnownGrammar, grammar_id):
        raise HTTPException(404, f"No known pattern {grammar_id}.")


@router.post("/undo", status_code=204)
def undo_removal(entry: SavedWord | KnownWord | KnownGrammar, conn: Conn) -> None:
    """Put back a removed word or pattern as the list had it. It does not need its lesson.
    \f

    Args:
        entry: The removed entry.
        conn: Database connection.
    """
    db_lessons.undo_removal(conn, entry)


# --- pasted text ---------------------------------------------------------------------------


@router.get("/paste")
def next_pasted(ctx: Ctx, conn: Conn) -> NextPasted | None:
    """The pasted text the next lesson would use, if one is waiting or has parts left.
    \f

    Args:
        ctx: App context.
        conn: Database connection.

    Returns:
        The text, or null.
    """
    exclude = db.content_exclusions(conn, ctx.settings.content_exclude)
    item = db_articles.next_pasted(conn, without_tags=exclude)
    if item is None:
        return None
    return NextPasted(title=item.title, part=item.parts_done + 1, parts_total=item.parts_total)


@router.post("/paste", status_code=201)
def paste_text(body: PasteIn, conn: Conn) -> PastedOut:
    """Store a private text. The next run with the source "paste" makes a lesson from it.
    \f

    Args:
        body: The text and its title.
        conn: Database connection.

    Returns:
        The id of the stored article.

    Raises:
        HTTPException: 422 if the text has no Japanese, or if the guardrail found orders to the
            model in it (llm/guard.py).
    """
    if not paste.is_japanese(body.text):
        raise HTTPException(422, "The text has no Japanese in it.")
    try:
        article = paste.add(conn, title=body.title, text=body.text)
    except Blocked as e:
        raise HTTPException(422, f"Not stored. {e}") from None
    return PastedOut(article_id=article.id)


# --- runs ----------------------------------------------------------------------------------


@router.post("/runs", status_code=202)
def start_run(body: RunRequest, ctx: Ctx, conn: Conn) -> RunStarted:
    """Start or resume a run, or remake a lesson. See RunRequest.
    \f

    Args:
        body: What to start or resume.
        ctx: App context.
        conn: Database connection.

    Returns:
        The run id, and whether it was resumed.

    Raises:
        HTTPException: 404 for an unknown run or lesson. 409 if a run is in progress, the lesson
            cannot be remade, or the configuration or word data is not ready.
    """
    day = body.lesson_date or ctx.today()
    resume, source = body.resume_run_id, body.source
    if body.remake_lesson_id is not None:
        stored_lesson(conn, body.remake_lesson_id)
    elif resume is None and not body.new_run:
        run = run_of_day(ctx.settings, conn, day, ctx.manager)
        if run and source is None and run.status != RunStatus.READY:
            source = run.source
        if (
            run
            and run.source == source
            and run.resumable
            and not article_failed(ctx.settings, conn, run.id)
        ):
            resume = run.id
    try:
        run_id = ctx.manager.start(
            lesson_date=day,
            resume_run_id=resume,
            source=source or DEFAULT_SOURCE,
            remake_lesson_id=body.remake_lesson_id,
            level=body.level,
            profile=body.profile,
        )
    except LookupError as e:
        raise HTTPException(404, str(e)) from None
    except (RunLocked, RemakeError) as e:
        raise HTTPException(409, str(e)) from None
    except ConfigError as e:
        raise HTTPException(409, f"Configuration error: {e}") from None
    except WordDataMissing as e:
        raise HTTPException(409, f"Word data missing: {e}") from None
    return RunStarted(id=run_id, resumed=resume is not None)


@router.get("/runs/unfinished")
def get_unfinished(ctx: Ctx, conn: Conn) -> list[UnfinishedRun]:
    """Runs that stopped without a lesson: paused and interrupted ones of any day, and those
    that failed in the last days.
    \f

    Args:
        ctx: App context.
        conn: Database connection.

    Returns:
        The runs, most recently updated first.
    """
    return unfinished_runs(ctx.settings, conn, ctx.manager, datetime.now(UTC))


@router.get("/runs/{run_id}")
def get_run(run_id: str, ctx: Ctx, conn: Conn) -> RunOut:
    """One run's status.
    \f

    Args:
        run_id: Run id.
        ctx: App context.
        conn: Database connection.

    Returns:
        The run.

    Raises:
        HTTPException: 404 if there is no such run.
    """
    return run_out(ctx.settings, conn, run_row(conn, run_id), ctx.manager)


@router.get("/runs/{run_id}/events", response_class=EventSourceResponse)
def run_events(stream: Annotated[EventStream, Depends(event_stream)]) -> Iterator[ServerSentEvent]:
    """Progress of a run as server-sent events: "progress" messages, then "status" events.

    The stream ends after the run stops, and a reconnect after that gets 204, which stops the
    browser's EventSource from reconnecting on its own. A run this server did not start gets
    one status event.
    \f

    Args:
        stream: The events to send, from event_stream.

    Yields:
        The events.
    """
    if stream.events is None:
        event = RunEvent(
            seq=0,
            type="status",
            status=stream.stored.status,
            error=stream.stored.error,
            resets_at=stream.stored.resets_at,
        )
        yield ServerSentEvent(data=event, event=event.type, id=event.status)
        return
    seen = stream.start
    while True:
        new, done = stream.events.wait(seen, timeout=10)
        for event in new:
            yield ServerSentEvent(data=event, event=event.type, id=str(event.seq))
        seen += len(new)
        if done:
            return


@router.get("/runs/{run_id}/making")
def making_of(run_id: str, ctx: Ctx, conn: Conn) -> MakingOf:
    """How a lesson was made: the article choice, every draft with the grader's, guardrail's
    and fidelity checker's reasons, and every LLM request.
    \f

    Args:
        run_id: Run id.
        ctx: App context.
        conn: Database connection.

    Returns:
        Everything stored about the run.

    Raises:
        HTTPException: 404 if there is no such run.
    """
    run = run_out(ctx.settings, conn, run_row(conn, run_id), ctx.manager)
    values = checkpoint_values(ctx.settings, run_id) or {}
    article = validated(Article, values.get("article"))
    part_index = values.get("part_index")
    calls = [dict(r) for r in db.llm_calls_for_run(conn, run_id)]
    return MakingOf(
        run=run,
        lesson_id=run_id if db_lessons.get_lesson(conn, run_id) else None,
        article=ArticleOut(
            id=article.id,
            title=article.title,
            author=article.author,
            url=article.url,
            published_on=article.published_on,
            licence=article.licence.code,
            content_tags=article.content_tags,
        )
        if article
        else None,
        curator_reason=values.get("curator_reason"),
        part=part_index + 1 if part_index is not None else None,
        parts_total=values.get("parts_total"),
        source_text=values.get("source_text"),
        next_node=next_node(values),
        drafts=draft_records(values),
        max_drafts=ctx.settings.max_drafts,
        llm_calls=[
            LLMCallOut(**call, draft=draft)
            for call, draft in zip(calls, call_drafts(calls, values), strict=True)
        ],
    )
