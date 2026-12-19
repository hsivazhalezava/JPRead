"""Fidelity checker: does the draft say what the source says (LLM, main)?

Only a major issue fails a draft (D34). Model only: numbers and names are checked in code by the
guardrail, and a draft that fails it never gets here (D24). Each draft is checked at most once. A
draft that passed the grader and the guardrail is checked right away. After the last draft, the
easiest unchecked one is, and the next one if that fails (D21).
"""

from __future__ import annotations

from digest.config import Role
from digest.grading.dates import date_notes
from digest.grading.rules import GradeReport
from digest.graph.deps import Deps
from digest.graph.nodes.guardrail import facts_passed
from digest.graph.state import (
    FidelityCheck,
    FidelityReport,
    LessonState,
    is_story,
    published_on,
)
from digest.prompts import fence

# Added to the prompt for SCP works. For news the prompt is sent without it.
STORY_RULES = """

The source is fiction from the SCP Foundation wiki: a tale, or a report about a strange object. \
Strange, impossible or unexplained things are not problems if the source has them too. These are \
problems as well:
- cause: events happen in another order
- added: a redaction (██, [編集済]) is filled in, or something the source leaves open is explained
- omission: an event the plot needs is missing, or the ending is missing or changed. The last \
paragraphs of the source count as the ending, also a note or record that follows the story"""


def _easiest(reports: dict[int, GradeReport]) -> int:
    """Index of the easiest draft: fewest level problems, then right length, then coverage
    and unlisted words.
    Ties go to the earlier draft.

    A draft that reached the LLM stage passed every code check, so it beats one that did not:
    the grammar of the other was never checked."""
    return max(
        reports,
        key=lambda i: (
            reports[i].stage == "llm",
            not reports[i].too_hard,
            -len(reports[i].offending_words),
            -len(reports[i].offending_grammar),
            -len(reports[i].hard_unlisted_words),
            reports[i].length_ok,
            reports[i].coverage,
            -reports[i].unlisted_share,
            -i,
        ),
    )


def unchecked_drafts(state: LessonState) -> set[int]:
    """Drafts that have not been through the fidelity checker.

    Args:
        state: Graph state.

    Returns:
        Their positions in drafts.
    """
    checked = {r["draft"] - 1 for r in state.get("fidelity_reports", [])}
    return set(range(len(state.get("drafts", [])))) - checked


def candidates(state: LessonState) -> set[int]:
    """Drafts that may still be published: not yet fidelity-checked, and past the guardrail.

    Args:
        state: Graph state.

    Returns:
        Their positions in drafts.
    """
    return {i for i in unchecked_drafts(state) if facts_passed(state, i)}


def ready_for_fidelity(state: LessonState) -> bool:
    """Whether the latest draft passed the grader and the guardrail, and is not checked yet.

    Args:
        state: Graph state.

    Returns:
        True if it can go to the fidelity checker now.
    """
    latest = len(state["drafts"]) - 1
    return (
        state["grade_reports"][latest]["passed"]
        and facts_passed(state, latest)
        and latest in unchecked_drafts(state)
    )


_LABELS = {
    "major": "Not faithful to the source",
    "minor": "Minor difference from the source",
}


def _problems(check: FidelityCheck) -> list[str]:
    problems = []
    for issue in check.issues:
        where = f'"{issue.draft_quote}"' if issue.draft_quote else "Missing from the text"
        said = f' (source: "{issue.source_quote}")' if issue.source_quote else ""
        problems.append(
            f"{_LABELS[issue.severity]}, {issue.kind}: {where}{said}. {issue.explanation}"
        )
    return problems


def fidelity(state: LessonState, deps: Deps) -> dict:
    """Check one draft against the source.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the fidelity reports, the chosen draft if it passed, and repair count.

    Raises:
        LLMError: If the LLM call fails.
    """
    drafts = state["drafts"]
    if ready_for_fidelity(state):
        index = len(drafts) - 1
    else:
        reports = state["grade_reports"]
        index = _easiest({i: GradeReport.model_validate(reports[i]) for i in candidates(state)})

    draft, source, article = drafts[index]["text"], state["source_text"], state["article"]
    system, user = deps.prompts.fidelity_check.render(
        published_on=published_on(state) or "unknown",
        relative_dates=date_notes(f"{article['title']}\n{source}", published_on(state)),
        title=fence(article["title"]),
        source_text=fence(source),
        draft=fence(draft),
        story_rules=STORY_RULES if is_story(state) else "",
    )
    result = deps.caller.call(
        role=Role.MAIN,
        node="fidelity_check",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=FidelityCheck,
        repairs_left=deps.repairs_left(state),
    )
    problems = _problems(result.output)
    report = FidelityReport(
        draft=index + 1,
        passed=all(i.severity == "minor" for i in result.output.issues),
        issues=result.output.issues,
        problems=problems,
    )
    deps.progress(f"fidelity: draft {index + 1} {'passed' if report.passed else 'failed'}")
    for problem in problems:
        deps.progress(f"  - {problem}")
    update: dict = {
        "fidelity_reports": [*state.get("fidelity_reports", []), report.model_dump(mode="json")],
        "repairs_used": state.get("repairs_used", 0) + result.repairs_used,
    }
    if report.passed:
        update["chosen_draft"] = index
    return update
