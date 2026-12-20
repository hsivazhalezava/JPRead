"""What a run's last checkpoint says about its drafts, for `digest show --drafts` and the API."""

from __future__ import annotations

import pydantic
from pydantic import BaseModel

from digest.grading.facts import FactReport
from digest.grading.rules import GradeReport
from digest.graph.state import FidelityReport


class DraftRecord(BaseModel):
    """A draft with every check's report. A report is None if the check did not run, or if it
    was stored by an older version of the graph and no longer validates."""

    index: int  # from 1
    text: str
    length_ratio: float
    topic_words: list[str]
    verdict: str | None  # the grader's short result
    grade: GradeReport | None
    facts: FactReport | None
    fidelity: FidelityReport | None
    chosen: bool


def validated[M: BaseModel](model: type[M], value: dict | None) -> M | None:
    """Read a checkpoint value that an older version of the graph may have written.

    Args:
        model: Expected model.
        value: Stored JSON value.

    Returns:
        The model, or None if there is no value or it does not validate.
    """
    if value is None:
        return None
    try:
        return model.model_validate(value)
    except pydantic.ValidationError:
        return None


# LangGraph keeps a channel with this name for each node that is still to run.
_NEXT = "branch:to:"


def next_node(values: dict) -> str | None:
    """The node a run was in, or would start next, when its last checkpoint was written.

    Read from the stored channels, because asking LangGraph takes the compiled graph and all its
    dependencies.

    Args:
        values: Graph state, as from runner.checkpoint_values.

    Returns:
        Name of the node, or None if the graph has ended or there is no checkpoint.
    """
    return next((key.removeprefix(_NEXT) for key in values if key.startswith(_NEXT)), None)


def draft_records(values: dict) -> list[DraftRecord]:
    """Match each draft with its reports.

    Args:
        values: Graph state, as from runner.checkpoint_values.

    Returns:
        The drafts in the order they were written.
    """
    grades = values.get("grade_reports", [])
    facts = {r["draft"]: r for r in values.get("fact_reports", [])}
    fidelity = {r["draft"]: r for r in values.get("fidelity_reports", [])}
    records = []
    for i, draft in enumerate(values.get("drafts", [])):
        grade = validated(GradeReport, grades[i] if i < len(grades) else None)
        records.append(
            DraftRecord(
                index=draft["index"],
                text=draft["text"],
                length_ratio=draft["length_ratio"],
                topic_words=draft.get("topic_words", []),
                verdict=grade.verdict if grade else None,
                grade=grade,
                facts=validated(FactReport, facts.get(draft["index"])),
                fidelity=validated(FidelityReport, fidelity.get(draft["index"])),
                chosen=values.get("chosen_draft") == i,
            )
        )
    return records
