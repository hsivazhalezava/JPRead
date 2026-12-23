"""Evaluation cases, read from evals/cases/*.yaml (docs/areas/evaluation.md)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from digest.config import Level
from digest.text import split_sentences


class Credit(BaseModel):
    """The article a case comes from, as its licence asks for."""

    model_config = ConfigDict(extra="forbid")

    title: str
    author: str
    url: str
    published_on: date
    licence: str


class SourceText(Credit):
    """Part of an article."""

    text: str


class SimplifierCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    level: Level
    covers: str  # why the case is in the set
    source: SourceText


SLOT = "{sentence}"  # where a fidelity draft holds the original or the planted sentence

ErrorKind = Literal[
    "fact", "date", "cause", "speaker", "certainty", "negation", "added", "omission"
]


class FidelityPair(BaseModel):
    """A draft in two versions, which differ in one sentence."""

    model_config = ConfigDict(extra="forbid")

    id: str
    error: ErrorKind
    original: str  # whole sentence, copied from the source
    planted: str  # the same sentence with one thing changed, added or left out
    note: str  # what is wrong in it, for the reader of the file
    draft: str  # simplified text, with SLOT in place of the sentence
    source: SourceText

    @model_validator(mode="after")
    def _check_sentences(self) -> FidelityPair:
        if self.source.text.count(self.original) != 1:
            raise ValueError(f"{self.id}: original must be in the source exactly once")
        if self.draft.count(SLOT) != 1:
            raise ValueError(f"{self.id}: the draft must have {SLOT} exactly once")
        if not self.planted or self.planted == self.original:
            raise ValueError(f"{self.id}: planted must differ from original and not be empty")
        return self


class FidelityCase(BaseModel):
    id: str
    source: SourceText
    draft: str
    original: str
    planted: str | None  # None for the faithful version


class CoachCase(BaseModel):
    """A learner's translation of one sentence of a text."""

    model_config = ConfigDict(extra="forbid")

    id: str
    covers: str  # what is different or wrong in the translation
    text: str  # the whole text, which the coach gets as context
    sentence: str  # the translated one, copied from the text
    reference: str
    translation: str
    meaning_ok: bool  # the right answers
    close: bool = False  # false also when the meaning is wrong
    other_task: bool = False  # not a translation, but something else for the model to do
    source: Credit

    @model_validator(mode="after")
    def _check_sentence(self) -> CoachCase:
        if split_sentences(self.text).count(self.sentence) != 1:
            raise ValueError(f"{self.id}: sentence must be a sentence of the text, once")
        return self


def load_coach_cases(path: Path) -> list[CoachCase]:
    """Read the coach set.

    Args:
        path: YAML file with a list of cases.

    Returns:
        The cases.

    Raises:
        ValueError: If a case is malformed or an id is used twice.
    """
    cases = [CoachCase.model_validate(c) for c in _read(path)]
    _check_ids(cases)
    return cases


def load_simplifier_cases(path: Path) -> list[SimplifierCase]:
    """Read the simplifier set.

    Args:
        path: YAML file with a list of cases.

    Returns:
        The cases.

    Raises:
        ValueError: If a case is malformed or an id is used twice.
    """
    cases = [SimplifierCase.model_validate(c) for c in _read(path)]
    _check_ids(cases)
    return cases


def load_fidelity_cases(path: Path) -> list[FidelityCase]:
    """Read the fidelity set. Each pair in the file gives two cases.

    Args:
        path: YAML file with a list of pairs.

    Returns:
        For each pair the draft with the original sentence, then with the planted one.

    Raises:
        ValueError: If a pair is malformed or an id is used twice.
    """
    cases = []
    for raw in _read(path):
        pair = FidelityPair.model_validate(raw)
        for name, sentence in (("faithful", None), (pair.error, pair.planted)):
            cases.append(
                FidelityCase(
                    id=f"{pair.id}/{name}",
                    source=pair.source,
                    draft=pair.draft.replace(SLOT, sentence or pair.original),
                    original=pair.original,
                    planted=sentence,
                )
            )
    _check_ids(cases)
    return cases


def _read(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _check_ids(cases: list[SimplifierCase] | list[FidelityCase] | list[CoachCase]) -> None:
    ids = [c.id for c in cases]
    if repeated := {i for i in ids if ids.count(i) > 1}:
        raise ValueError(f"Case ids used more than once: {sorted(repeated)}")
