"""Domain models shared across sources, grading and the graph (SPEC section 9)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Source = Literal["wikinews", "scp_jp", "tadoku", "paste"]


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
    status: Literal["unused", "in_progress", "used", "failed"] = "unused"
    parts_total: int | None = None
    parts_done: int = 0


class LessonResult(BaseModel):
    article_id: str
    title: str
    url: str | None
    published_on: date | None
    part: int
    parts_total: int
    target_level: str
    estimated_level: str | None
    harder_than_requested: bool
    length_off_target: bool
    drafts_used: int
    chosen_draft: int | None
    text: str
    sentences: list[str]
    length_ratio: float
    attribution: str
    generated_in_dev_mode: bool
