"""Request and response models of the HTTP API (docs/areas/api-data.md)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from digest.config import Level, Profile
from digest.grading.glossary import DictionarySource
from digest.graph.deps import NodeState
from digest.graph.history import DraftRecord
from digest.models import (
    Exclusion,
    Lesson,
    LessonStatus,
    LessonStep,
    Progress,
    Rating,
    RunSource,
    RunStatus,
    Sentence,
    SentenceFeedback,
    Source,
)
from digest.sources.paste import MAX_CHARS
from digest.speech.voicevox import Voice

AudioState = Literal["all", "some", "none"]  # how many sentences have audio, or the book
SetupItem = Literal["wikinews", "scp", "jmdict", "word_list"]
SetupState = Literal["idle", "running", "done", "failed"]


class SentenceOut(Sentence):
    audio_url: str | None = None


class BookOut(BaseModel):
    level: int  # Tadoku's own level, 0 to 5
    pdf_url: str
    audio_url: str


class LessonOut(Lesson):
    source: Source
    sentences: list[SentenceOut]
    book: BookOut | None = None
    progress: Progress
    rating: Rating | None
    feedback: list[SentenceFeedback]  # on the translations sent to the coach
    is_remake: bool
    newer_id: str | None  # the lesson that replaced it. None if it is not outdated


class ProgressIn(BaseModel):
    """What the learner did. Any request makes a new lesson a started one."""

    step: LessonStep | None = None  # the step that is open
    finished: bool = False  # True marks the lesson as done; False never takes that back


class RatingIn(BaseModel):
    rating: Rating


class TranslationIn(BaseModel):
    sentence: int  # number of the sentence, from 1
    translation: str = Field(min_length=1, max_length=1000, pattern=r"\S")


class CoachRequest(BaseModel):
    translations: list[TranslationIn] = Field(min_length=1, max_length=200)


class WordIn(BaseModel):
    """Request to save a word of a lesson or mark it as known. The client does not send the meaning:
    the server takes it from the lesson or JMdict."""

    lesson_id: str
    word: str  # dictionary form
    reading: str


class KnownGrammarIn(BaseModel):
    """The pattern of a note of a lesson."""

    lesson_id: str
    pattern: str


class KnownNote(BaseModel):
    """A grammar note of a lesson that the learner knows, also in another spelling."""

    pattern: str  # as the note has it
    known_ids: list[int]  # the known patterns that match it


class PasteIn(BaseModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    text: str = Field(min_length=1, max_length=MAX_CHARS, pattern=r"\S")


class NextPasted(BaseModel):
    """The pasted text that a run with the source "paste" would use now."""

    title: str
    part: int  # from 1
    parts_total: int | None  # None until its first lesson is made


class PastedOut(BaseModel):
    """The text is stored. A run with the source "paste" makes the lesson."""

    article_id: str


class MeaningOut(BaseModel):
    word: str
    reading: str
    meaning: str | None  # None if JMdict has none
    meaning_source: DictionarySource | None


class LessonSummary(BaseModel):
    id: str
    article_id: str  # the same for all parts of one text, and for all versions of a part
    lesson_date: date
    source: Source
    title: str
    published_on: date | None
    part: int
    parts_total: int
    target_level: str | None  # None for a Tadoku book, which has book_level
    estimated_level: str | None
    book_level: int | None
    harder_than_requested: bool
    length_off_target: bool
    generated_in_dev_mode: bool
    audio: AudioState
    status: LessonStatus
    is_remake: bool
    newer_id: str | None  # as in LessonOut


class RemakeProfile(BaseModel):
    profile: Profile
    models: dict[str, str]  # model id by step, as a remake started now would use them
    error: str | None  # why it cannot be used


class RemakeOptions(BaseModel):
    """What a remake of a lesson can use, and what the lesson was made with. The steps are those
    that a remake runs."""

    level: Level  # the target of the lesson
    levels: list[Level]
    made_with_profile: Profile
    made_with: dict[str, str]  # model id by step
    profile: Profile  # the one in use
    profiles: list[RemakeProfile]


class RunOut(BaseModel):
    id: str
    source: str
    lesson_date: date
    target_level: str
    mode: str
    status: RunStatus
    error: str | None
    active: bool  # being generated now, by the server or the CLI
    resumable: bool  # POST /api/runs with this id continues from the last checkpoint
    resets_at: datetime | None  # when the limit that paused it resets
    trace_url: str | None
    is_remake: bool
    remade_from_id: str | None  # the lesson. None also if it was deleted
    remade_from_date: date | None  # lesson_date of that lesson
    started_at: datetime
    updated_at: datetime


class UnfinishedRun(BaseModel):
    run: RunOut
    title: str | None  # of its article, None if it has not picked one
    can_continue: bool  # False also if its article was given up on: it would only fail again


class TodayOut(BaseModel):
    date: date
    lesson: LessonOut | None
    run: RunOut | None  # the one being made now, else the latest for today


class RunRequest(BaseModel):
    """Start or resume a run.

    With resume_run_id, that run continues. With new_run, a new run starts, at the level set
    now. Otherwise the latest run for the date continues if it can, and a new run starts if it
    cannot or if its article was given up on. A remake that stopped continues only by its id.

    source is for a new run. Left out, it is that of the run that cannot continue, or Wikinews.
    If it differs from the latest run's, a new run starts.

    With remake_lesson_id, a new run makes that lesson again. level and profile are for a remake
    only. Left out, they are the target of the lesson and the profile in use.
    """

    resume_run_id: str | None = None
    new_run: bool = False
    source: RunSource | None = None
    lesson_date: date | None = None  # defaults to today
    remake_lesson_id: str | None = None
    level: Level | None = None
    profile: Profile | None = None

    @model_validator(mode="after")
    def _one_choice(self) -> Self:
        if self.remake_lesson_id is None:
            if self.level is not None or self.profile is not None:
                raise ValueError("level and profile are only for a remake.")
        elif self.new_run or self.resume_run_id is not None or self.source is not None:
            raise ValueError("A remake is a new run and keeps the source of its lesson.")
        if self.new_run and self.resume_run_id is not None:
            raise ValueError("Use resume_run_id or new_run, not both.")
        if self.source is not None and self.resume_run_id is not None:
            raise ValueError("A resumed run keeps its source.")
        return self


class RunStarted(BaseModel):
    """The run has started on the server. Follow it with GET /api/runs/{id}/events."""

    id: str
    resumed: bool


class RunEvent(BaseModel):
    seq: int
    type: Literal["node", "progress", "status"]
    node: str | None = None  # the graph node, or the one a progress message comes from
    state: NodeState | None = None  # for a node event
    message: str | None = None
    status: RunStatus | None = None
    error: str | None = None
    resets_at: datetime | None = None


class LLMCallOut(BaseModel):
    created_at: datetime
    node: str
    purpose: str
    role: str
    model: str
    mode: str
    outcome: str
    error: str | None
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: int | None
    draft: int | None


class ArticleOut(BaseModel):
    id: str
    title: str
    author: str
    url: str | None
    published_on: date | None
    licence: str
    content_tags: list[str]


class MakingOf(BaseModel):
    run: RunOut
    lesson_id: str | None
    article: ArticleOut | None
    curator_reason: str | None
    part: int | None  # from 1
    parts_total: int | None
    source_text: str | None
    next_node: str | None  # where an unfinished run is or stopped. None once the graph has ended
    drafts: list[DraftRecord]
    max_drafts: int  # the limit now, which may have been another one for this run
    llm_calls: list[LLMCallOut]


class BudgetOut(BaseModel):
    model: str
    steps: list[str]  # steps using this model in the current profile
    used: int
    limit: int
    remaining: int


class SpendingOut(BaseModel):
    """Cost of this month's requests in EUR, with what is reserved for those in progress."""

    spent: float
    limit: float
    resets_at: datetime


class VoiceOut(BaseModel):
    speaker: int  # VOICEVOX style id used for new audio
    credit: str | None  # None when VOICEVOX does not answer
    # Every voice VOICEVOX offers, to choose from. Empty when VOICEVOX does not answer.
    available: list[Voice]


class SettingsOut(BaseModel):
    level: Level
    levels: list[Level]
    default_level: str
    voice: VoiceOut
    exclude: list[Exclusion]  # topics left out of lessons
    exclude_options: list[Exclusion]
    profile: Profile
    budget: list[BudgetOut]
    budget_resets_at: datetime
    spending: SpendingOut
    schedule: bool


class SettingsIn(BaseModel):
    """Settings to change. A field left out keeps its value."""

    level: Level | None = None
    speaker: int | None = None  # a style id from voice.available
    exclude: list[Exclusion] | None = None  # the whole list; empty leaves nothing out
    monthly_eur: float | None = Field(default=None, ge=0, le=1000, allow_inf_nan=False)


class SetupOut(BaseModel):
    state: SetupState
    message: str | None
    missing: list[SetupItem]


class StatusOut(BaseModel):
    setup: SetupOut
    llm_ready: bool
    llm_error: str | None
    profile: Profile
    tracing: bool
    schedule: bool
