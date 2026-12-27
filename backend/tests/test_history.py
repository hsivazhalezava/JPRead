"""Which draft each LLM request of a run was about."""

from __future__ import annotations

from typing import Any

from digest.graph.history import call_drafts

FAILED = {"passed": False}
PASSED = {"passed": True}


def calls(*made: str) -> list[dict[str, str]]:
    """Requests from "node" or "node outcome"."""
    pairs = [(*call.split(), "ok")[:2] for call in made]
    return [{"node": node, "outcome": outcome} for node, outcome in pairs]


def state(grades: list[dict], fidelity: list[int], next_node: str | None = None) -> dict[str, Any]:
    drafts = range(1, len(grades) + 1)
    return {
        "drafts": [{"index": i} for i in drafts],
        "grade_reports": grades,
        "fact_reports": [{"draft": i, "passed": True} for i in drafts],
        "fidelity_reports": [{"draft": i} for i in fidelity],
        **({f"branch:to:{next_node}": None} if next_node else {}),
    }


def test_repairs_and_retries_belong_to_the_draft_they_are_for() -> None:
    made = calls(
        "curator",
        "simplifier transient_error",
        "simplifier invalid_output",
        "simplifier",
        "grammar_check",
        "simplifier",
        "grammar_check invalid_output",
        "grammar_check",
        "fidelity_check",
        "translator",
    )
    expected = [None, 1, 1, 1, 1, 2, 2, 2, 2, None]
    assert call_drafts(made, state([FAILED, PASSED], [2])) == expected


def test_after_the_last_draft_the_fidelity_check_goes_back_to_an_earlier_one() -> None:
    made = calls(*["simplifier", "grammar_check"] * 3, "fidelity_check", "fidelity_check")
    drafts = call_drafts(made, state([FAILED] * 3, [3, 1]))
    assert drafts == [1, 1, 2, 2, 3, 3, 3, 1]


def test_a_fidelity_check_without_a_report_is_of_the_last_draft_if_that_one_passed() -> None:
    made = calls("simplifier", "grammar_check", "fidelity_check transient_error")
    assert call_drafts(made, state([PASSED], [], "fidelity")) == [1, 1, 1]
    assert call_drafts(made, state([FAILED], [], "fidelity")) == [1, 1, None]


def test_no_draft_is_guessed_if_an_answer_was_lost() -> None:
    made = calls("simplifier", "simplifier", "grammar_check")
    assert call_drafts(made, state([PASSED], [])) == [None, None, None]
