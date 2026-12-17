"""Graph state and LLM output schemas.

The state holds plain JSON values (dicts, lists, strings), not Pydantic objects, so every
checkpoint serialises without custom type registration and resumes across code changes.
"""

from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import BaseModel, Field

from digest.grading.rules import GrammarIssue

Status = Literal["running", "paused_quota", "failed", "ready"]


class LessonState(TypedDict, total=False):
    run_id: str
    lesson_date: str  # ISO date
    source: str
    target_level: Literal["N5", "N4", "N3", "N2", "N1"]
    mode: str
    catalog_item_id: str
    article: dict  # digest.models.Article as JSON
    curator_reason: str
    part_index: int
    parts_total: int
    source_text: str
    drafts: list[dict]  # {"index", "text", "sentences", "length_ratio", "topic_words"}
    grade_reports: list[dict]  # digest.grading.rules.GradeReport as JSON
    repairs_used: int
    result: dict | None
    status: Status


# --- structured outputs -------------------------------------------------------------------------


class CuratorChoice(BaseModel):
    candidate_id: str = Field(description="Id of the chosen candidate, exactly as listed")
    reason: str = Field(description="One sentence in English")
    content_tags: list[str] = Field(description="1-5 short English tags in lower case")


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
