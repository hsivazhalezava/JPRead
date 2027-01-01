"""Domain models shared across sources, grading and the graph (docs/areas/api-data.md)."""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Source(StrEnum):
    WIKINEWS = "wikinews"
    SCP_JP = "scp_jp"
    TADOKU = "tadoku"
    PASTE = "paste"


# What a run can be started with.
RunSource = Literal[Source.WIKINEWS, Source.SCP_JP, Source.TADOKU, Source.PASTE]
DEFAULT_SOURCE = Source.WIKINEWS

# Topics the learner can leave out of lessons (docs/areas/sources.md). A text that has one keeps
# it as a content tag.
Exclusion = Literal["sexual_content", "graphic_self_harm"]


LessonStep = Literal["listen", "read", "translate"]
LessonStatus = Literal["new", "started", "done"]
Rating = Literal["too_easy", "right", "too_hard"]
# The coach on a translation: loose passes with a warning, too_far and wrong fail.
Verdict = Literal["right", "loose", "too_far", "wrong"]
MeaningSource = Literal["llm", "jmdict", "jmdict_parts"]


class RunStatus(StrEnum):
    """Stored in the runs table. In graph state use .value, see graph/state.py."""

    RUNNING = "running"
    PAUSED_QUOTA = "paused_quota"
    PAUSED_SPENDING = "paused_spending"  # the monthly limit in EUR
    FAILED = "failed"
    READY = "ready"
    INTERRUPTED = "interrupted"  # the process stopped mid-run


class ItemStatus(StrEnum):
    """As in the CHECK on catalog_items (db.py)."""

    UNUSED = "unused"
    IN_PROGRESS = "in_progress"
    USED = "used"
    FAILED = "failed"


class Licence(BaseModel):
    code: str  # "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-NC-ND-4.0", "private"
    url: str | None
    allow_adapt: bool  # may the app create an adapted version
    allow_share: bool  # may the result be exported or committed
    share_alike: bool


class Article(BaseModel):
    id: str
    source: Source
    title: str
    author: str
    url: str | None
    published_on: date | None
    text: str | None  # None for Tadoku
    asset_urls: dict[str, str] = Field(default_factory=dict)
    licence: Licence
    content_tags: list[str] = Field(default_factory=list)


class CatalogItem(BaseModel):
    id: str
    source: Source
    article_id: str
    title: str
    opening: str  # first ~200 characters, shown to the curator
    status: ItemStatus = ItemStatus.UNUSED
    parts_total: int | None = None
    parts_done: int = 0


class RubySpan(BaseModel):
    text: str
    reading: str | None = None  # hiragana, only where furigana is shown


class LessonToken(BaseModel):
    surface: str
    dictionary_form: str
    reading: str  # reading of the dictionary form
    level: str | None  # None if the word is not in the JLPT list, or not a content word
    # False for particles, names and numbers, which get no level.
    is_content_word: bool = False
    part_of_speech: str | None = None  # None for punctuation and symbols
    # Names from grading/forms.py, in order. Empty if the word is in the dictionary form, or has an
    # ending without a name.
    forms: list[str] = Field(default_factory=list)
    endings: int = 0  # how many of the next tokens are shown with this one as one word
    is_potential_verb: bool = False  # the dictionary form is itself a potential: 読める
    ruby: list[RubySpan]


class Sentence(BaseModel):
    index: int  # from 1
    ja: str
    spoken: str | None = None  # what to say for ja, if it has ruby readings
    tokens: list[LessonToken] = Field(default_factory=list)
    en: str | None = None
    audio_path: str | None = None  # relative to the data directory
    check_reading: bool = False  # the voice may read a word differently from the furigana


class GlossaryItem(BaseModel):
    word: str  # dictionary form
    reading: str
    level: str | None
    # None when neither the translator nor JMdict has one; the word is kept for its reading.
    meaning: str | None
    # jmdict_parts: built from the meanings of the parts, e.g. 容疑 (suspicion) + 者 (person).
    meaning_source: MeaningSource | None


class GrammarExample(BaseModel):
    ja: str = Field(description="New Japanese sentence that uses the pattern")
    phrase: str = Field(description="Exact phrase from ja that shows the pattern")
    en: str = Field(description="English translation of ja")


class GrammarNote(BaseModel):
    sentence: int = Field(description="Number of the sentence it appears in")
    phrase: str = Field(
        description="Exact phrase from that sentence: the pattern and the 1-3 words it needs"
    )
    pattern: str = Field(description="Grammar pattern, e.g. 〜によると")
    explanation: str = Field(description="1-2 English sentences: meaning and use here")
    # None if the model gave none.
    level: Literal["N5", "N4", "N3", "N2", "N1"] | None = Field(
        default=None, description="Approximate JLPT level of the pattern"
    )
    examples: list[GrammarExample] = Field(
        default_factory=list, description="2 short example sentences"
    )


class LessonExample(GrammarExample):
    tokens: list[LessonToken]


class LessonGrammarNote(GrammarNote):
    """A grammar note as saved: its examples passed the checks and have furigana."""

    examples: list[LessonExample] = Field(default_factory=list)


class SavedWord(BaseModel):
    id: int
    word: str  # dictionary form
    reading: str
    meaning: str | None
    meaning_source: MeaningSource | None
    lesson_id: str | None  # where it was saved first. None once that lesson is deleted
    lesson_title: str | None
    saved_at: str  # UTC ISO timestamp


class KnownWord(BaseModel):
    id: int
    word: str  # dictionary form
    reading: str
    meaning: str | None
    meaning_source: MeaningSource | None
    lesson_id: str | None  # like that of a saved word
    lesson_title: str | None
    known_at: str  # UTC ISO timestamp


class KnownGrammar(BaseModel):
    id: int
    pattern: str  # as the note has it
    lesson_id: str | None  # like that of a saved word
    lesson_title: str | None
    known_at: str  # UTC ISO timestamp


class Progress(BaseModel):
    """How far the learner got in a lesson."""

    status: LessonStatus = "new"
    last_step: LessonStep | None = None


class SentenceFeedback(BaseModel):
    """The coach's answer to the learner's translation of one sentence."""

    sentence: int  # number of the sentence, from 1
    translation: str  # what the learner wrote
    verdict: Verdict
    comment: str


class ListedBook(BaseModel):
    """A Tadoku book as the list page shows it."""

    id: int
    title: str = Field(min_length=1)
    level: int = Field(ge=0, le=5)  # Tadoku's own level
    narrated: bool


class Book(BaseModel):
    """Files of a Tadoku lesson, shown as they are in place of text and sentences."""

    level: int  # Tadoku's own level, 0 to 5
    pdf_path: str  # both relative to the data directory
    audio_path: str


class Lesson(BaseModel):
    id: str  # same as the run id
    lesson_date: date
    article_id: str
    title: str
    url: str | None
    published_on: date | None
    part: int
    parts_total: int
    target_level: str | None  # None for a book
    estimated_level: str | None
    harder_than_requested: bool
    length_off_target: bool
    drafts_used: int
    chosen_draft: int | None
    text: str
    source_text: str
    sentences: list[Sentence]
    glossary: list[GlossaryItem] = Field(default_factory=list)
    grammar_notes: list[LessonGrammarNote] = Field(default_factory=list)
    length_ratio: float
    attribution: str
    dictionary_credit: str | None = None  # set if a meaning comes from JMdict (CC BY-SA)
    voice_credit: str | None = None  # set if there is audio
    generated_in_dev_mode: bool  # made with the lite profile, which was called dev mode
    trace_id: str | None = None
    book: Book | None = None  # set for Tadoku, which has no text here
