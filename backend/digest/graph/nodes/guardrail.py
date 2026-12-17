"""Fact guardrail on every new draft (code only, D24). A draft that fails is never published."""

from __future__ import annotations

from datetime import date

from digest.grading.facts import check_facts
from digest.graph.deps import Deps
from digest.graph.state import LessonState


def facts_passed(state: LessonState, index: int) -> bool:
    """Whether a draft passed the fact guardrail.

    Args:
        state: Graph state.
        index: Position of the draft in drafts.

    Returns:
        False if its report failed. True if it passed, or if it has no report because the run
        was checkpointed before the guardrail existed.
    """
    for r in state.get("fact_reports", []):
        if r["draft"] == index + 1:
            return r["passed"]
    return True


def guardrail(state: LessonState, deps: Deps) -> dict:
    """Check the latest draft's numbers and names against the source.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the fact reports.
    """
    draft = state["drafts"][-1]
    article = state["article"]
    published = article.get("published_on")
    report = check_facts(
        draft["text"],
        draft_number=draft["index"],
        source=state["source_text"],
        title=article["title"],
        published_on=date.fromisoformat(published) if published else None,
    )
    deps.progress(f"guardrail: draft {draft['index']} {'passed' if report.passed else 'failed'}")
    for problem in report.problems:
        deps.progress(f"  - {problem}")
    return {"fact_reports": [*state.get("fact_reports", []), report.model_dump(mode="json")]}
