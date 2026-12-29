"""Graph state and LLM output schemas.

The state holds plain JSON values (dicts, lists, strings), not Pydantic objects, so every
checkpoint serialises without custom type registration and resumes across code changes.

That includes enums: write RunStatus.READY.value, not RunStatus.READY. LangGraph stores a StrEnum
member as a reference to its class instead of a string, and warns that a future version will
refuse to load it. Comparing a stored string with a member works.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, TypedDict

from pydantic import BaseModel, Field

from digest.grading.rules import GrammarIssue
from digest.models import Exclusion, GrammarNote, Source


class LessonState(TypedDict, total=False):
    run_id: str
    lesson_date: str  # ISO date
    source: str
    target_level: Literal["N5", "N4", "N3", "N2", "N1"]
    mode: str
    remake: bool  # makes a saved lesson again. Missing in other runs
    catalog_item_id: str | None  # None after a text was left out, until the next choice
    article: dict | None  # digest.models.Article as JSON. None like catalog_item_id
    book: dict  # digest.sources.tadoku.TadokuBook as JSON, only for Tadoku
    curator_reason: str
    left_out: bool  # the text has a topic the learner leaves out, so another one is picked
    left_out_count: int  # texts left out so far in this run
    part_index: int
    parts_total: int
    source_text: str
    marked_text: str  # source_text with its ruby readings marked, see digest.text
    drafts: list[dict]  # {"index", "text", "length_ratio", "topic_words"}
    grade_reports: list[dict]  # digest.grading.rules.GradeReport as JSON
    fact_reports: list[dict]  # digest.grading.facts.FactReport as JSON, one per draft
    fidelity_reports: list[dict]  # FidelityReport as JSON
    chosen_draft: int  # position in drafts of the one to publish; missing if none is used
    translation: dict  # Translation as JSON
    glossary_words: list[dict]  # digest.grading.glossary.GlossaryWord, sent to the translator
    sentences: list[dict]  # digest.models.Sentence as JSON
    glossary: list[dict]  # digest.models.GlossaryItem as JSON
    grammar_notes: list[dict]  # digest.models.LessonGrammarNote as JSON
    voice_credit: str | None
    repairs_used: int
    result: dict | None  # digest.models.Lesson as JSON
    error: str | None
    status: str  # value of a digest.models.RunStatus, see above


def is_story(state: LessonState) -> bool:
    """Whether the article is fiction. News and stories have their own prompts.

    Args:
        state: Graph state.

    Returns:
        True for SCP works.
    """
    return state["article"].get("source") == Source.SCP_JP


def published_on(state: LessonState) -> date | None:
    """Publication date of the article, which words such as 昨年 count from.

    Args:
        state: Graph state.

    Returns:
        The date, or None if the source has none. None for a story too: its 昨年 is a year in
        the story.
    """
    if is_story(state):
        return None
    value = state["article"].get("published_on")
    return date.fromisoformat(value) if value else None


# --- structured outputs -------------------------------------------------------------------------


class CuratorChoice(BaseModel):
    candidate_id: str = Field(description="Id of the chosen candidate, exactly as listed")
    reason: str = Field(description="One sentence in English")
    content_tags: list[str] = Field(description="1-5 short English tags in lower case")


RejectReason = Literal[Exclusion, "unreadable"]


class RejectedStory(BaseModel):
    candidate_id: str = Field(description="Id of the rejected candidate, exactly as listed")
    reason: RejectReason
    evidence: str = Field(description="Short quote from the text that shows the reason")


class StoryChoice(BaseModel):
    # First, so that the model does not reject the rest to justify its choice.
    rejected: list[RejectedStory] = Field(
        description="Candidates that clearly fit a listed reason. Empty if none does"
    )
    candidate_id: str = Field(
        description="Id of the chosen candidate, exactly as listed. Empty if all are rejected"
    )
    reason: str = Field(description="One sentence in English")
    content_tags: list[str] = Field(description="1-5 short English tags in lower case")


class FoundTopic(BaseModel):
    topic: Exclusion
    evidence: str = Field(description="Short quote from the text that shows it")


class ContentCheck(BaseModel):
    found: list[FoundTopic] = Field(
        default_factory=list, description="Listed topics the text clearly has. Empty if none"
    )


class SimplifiedText(BaseModel):
    text: str = Field(description="The rewritten Japanese text")
    topic_words: list[str] = Field(
        default_factory=list,
        description="Up to 3 hard topic words kept in the text, written as in the text",
    )


class GrammarCheck(BaseModel):
    offending_grammar: list[GrammarIssue] = Field(default_factory=list)
    hard_unlisted_words: list[str] = Field(default_factory=list)
    estimated_level: Literal["N5", "N4", "N3", "N2", "N1"]


class FidelityIssue(BaseModel):
    kind: Literal["number", "name", "date", "cause", "claim", "added", "omission"]
    source_quote: str = Field(description="Exact phrase from the source, empty for added")
    draft_quote: str = Field(description="Exact phrase from the draft, empty for omission")
    explanation: str = Field(description="One English sentence saying what to correct")
    severity: Literal["major", "minor"] = Field(
        default="major",  # if the model leaves it out
        description="major if the draft must not be published like this",
    )


class FidelityCheck(BaseModel):
    issues: list[FidelityIssue] = Field(default_factory=list)


class SentenceTranslation(BaseModel):
    index: int = Field(description="Sentence number, as listed")
    en: str = Field(description="English translation")


class WordMeaning(BaseModel):
    word: str = Field(description="The word, exactly as listed")
    meaning: str = Field(description="Short English meaning in this text")


class Translation(BaseModel):
    sentences: list[SentenceTranslation]
    glossary: list[WordMeaning] = Field(default_factory=list)
    grammar_notes: list[GrammarNote] = Field(default_factory=list, description="4 to 6 notes")


# --- node reports -------------------------------------------------------------------------------


class FidelityReport(BaseModel):
    draft: int  # number of the draft, from 1
    passed: bool
    issues: list[FidelityIssue]
    problems: list[str]  # human-readable, fed back to the simplifier
