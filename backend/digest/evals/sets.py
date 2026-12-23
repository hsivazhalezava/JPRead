"""What each evaluation set runs and how it is scored (docs/areas/evaluation.md).

A set calls the real graph node on a state built from the case, so the prompt, the output schema
and the validators are tested together. The coach is not in the graph, so its set wraps the call.
Scores come from the saved node output, not from the call, so a changed threshold or scoring rule
needs no new requests.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median
from typing import Any, Literal

from pydantic import BaseModel

from digest.coach import NOT_A_TRANSLATION, ask_coach, verdict_for
from digest.evals.cases import (
    CoachCase,
    FidelityCase,
    SimplifierCase,
    SourceText,
    load_coach_cases,
    load_fidelity_cases,
    load_simplifier_cases,
)
from digest.graph.deps import Deps
from digest.graph.nodes.fidelity import fidelity
from digest.graph.nodes.grader import grade_latest
from digest.graph.nodes.guardrail import guardrail
from digest.graph.nodes.simplifier import simplifier
from digest.graph.state import FidelityIssue, LessonState
from digest.models import Sentence, Source
from digest.text import split_sentences

SetName = Literal["simplifier", "simplifier_scp", "fidelity", "coach"]


class Score(BaseModel):
    """Result of one attempt at a case."""

    passed: bool
    label: str  # short result for the report
    details: list[str] = []
    length_ratio: float | None = None  # simplifier only
    length_ok: bool | None = None


@dataclass(frozen=True)
class EvalSet:
    name: SetName
    prompt: str  # attribute of digest.prompts.Prompts
    needs_words: bool  # whether scoring grades the level, with the JLPT word list and JMdict
    checks_version: int  # raise it when the output checks of the node change, to rerun the cases
    load: Callable[[Path], list[Any]]
    state: Callable[[Any], LessonState | dict]
    node: Callable[[Any, Deps], dict]  # the state of the case -> its update
    score: Callable[[Any, Any, Deps], Score]  # the case and its updated state
    # From the cases with all their attempts to the lines at the top of the report.
    summary: Callable[[list[tuple[Any, list[Score]]]], dict[str, str]]
    uses_terms: bool = False  # whether the SCP terms are left out of the grading


def majority_passed(scores: list[Score]) -> bool:
    """Verdict for a case that was tried more than once.

    Args:
        scores: Scores of its attempts.

    Returns:
        True if more than half of them passed.
    """
    return 2 * sum(s.passed for s in scores) > len(scores)


def _article(source: SourceText) -> dict:
    return source.model_dump(mode="json", include={"title", "published_on"})


def _share(n: int, total: int) -> str:
    return f"{n} of {total}"


# --- simplifier ---------------------------------------------------------------------------------


def _simplifier_state(case: SimplifierCase) -> LessonState:
    return {
        "run_id": "eval-simplifier",
        "target_level": case.level,
        "article": _article(case.source),
        "source_text": case.source.text,
    }


def _story_state(case: SimplifierCase) -> LessonState:
    state = _simplifier_state(case)
    return {**state, "article": {**state["article"], "source": Source.SCP_JP.value}}


def _score_draft(case: SimplifierCase, state: LessonState, deps: Deps) -> Score:
    facts = guardrail(state, deps)["fact_reports"][-1]
    grade = grade_latest(state, deps)
    failed = [name for name, ok in (("facts", facts["passed"]), ("level", grade.passed)) if not ok]
    return Score(
        passed=not failed,
        label=f"{' and '.join(failed)} failed" if failed else "passed",
        details=facts["problems"] + grade.problems,
        length_ratio=grade.length_ratio,
        length_ok=grade.length_ok,
    )


def _simplifier_summary(results: list[tuple[SimplifierCase, list[Score]]]) -> dict[str, str]:
    n = len(results)
    attempts = [s for _, scores in results for s in scores]
    with_text = [s for s in attempts if s.length_ratio is not None]
    facts_failed = sum("facts" in s.label for s in attempts)
    level_failed = sum("level" in s.label for s in attempts)
    return {
        "First drafts that pass": _share(sum(majority_passed(s) for _, s in results), n),
        "Attempts failing the fact check": _share(facts_failed, len(attempts)),
        "Attempts failing the level check": _share(level_failed, len(attempts)),
        "Attempts in the length range": _share(
            sum(bool(s.length_ok) for s in attempts), len(attempts)
        ),
        "Median length": f"{median(s.length_ratio for s in with_text):.0%}" if with_text else "-",
    }


# --- fidelity -----------------------------------------------------------------------------------

MISQUOTE_MATCH = 0.7


def _fidelity_state(case: FidelityCase) -> LessonState:
    return {
        "run_id": "eval-fidelity",
        "article": _article(case.source),
        "source_text": case.source.text,
        "drafts": [{"index": 1, "text": case.draft}],
        # Passed, so this draft goes straight to the check.
        "fact_reports": [{"draft": 1, "passed": True}],
        "grade_reports": [{"passed": True}],
    }


def _overlaps(quote: str, phrase: str, text: str) -> bool:
    """Whether a quote from a text covers any of a phrase of it.

    A short quote can be in the text more than once; one place inside the phrase is enough.

    Models sometimes miscopy characters (玉術館 for 美術館). A quote that is not in the text has to
    share MISQUOTE_MATCH of the shorter one with the phrase. Single characters do not count:
    unrelated sentences have many particles in common.
    """
    quote, phrase, text = (unicodedata.normalize("NFKC", s).strip() for s in (quote, phrase, text))
    if not quote or not phrase:
        return False
    p = text.find(phrase)
    if quote in text and p >= 0:
        # Every place where the quote would share at least one character with the phrase.
        return text.find(quote, max(0, p - len(quote) + 1), p + len(phrase) + len(quote) - 1) >= 0
    blocks = SequenceMatcher(None, quote, phrase, autojunk=False).get_matching_blocks()
    shared = sum(b.size for b in blocks if b.size > 1)
    return shared >= MISQUOTE_MATCH * min(len(quote), len(phrase))


def points_at(issue: FidelityIssue, case: FidelityCase) -> bool:
    """Whether a reported issue is about the planted sentence, and not about something else.

    Args:
        issue: Issue the model reported.
        case: A case with a planted error.

    Returns:
        True if it quotes the planted sentence of the draft, or the original one of the source.
    """
    return _overlaps(issue.draft_quote, case.planted or "", case.draft) or _overlaps(
        issue.source_quote, case.original, case.source.text
    )


def _score_check(case: FidelityCase, state: LessonState, deps: Deps) -> Score:
    report = state["fidelity_reports"][-1]
    problems = report["problems"]
    if case.planted is None:
        ok = report["passed"]
        return Score(passed=ok, label="passed" if ok else "false alarm", details=problems)
    if report["passed"]:
        return Score(passed=False, label="missed")
    issues = [FidelityIssue.model_validate(i) for i in report["issues"]]
    caught = any(points_at(i, case) for i in issues)
    return Score(
        passed=caught, label="caught" if caught else "missed, other problem", details=problems
    )


def _fidelity_summary(results: list[tuple[FidelityCase, list[Score]]]) -> dict[str, str]:
    planted = [scores for case, scores in results if case.planted]
    faithful = [scores for case, scores in results if not case.planted]
    return {
        "Errors caught": _share(sum(map(majority_passed, planted)), len(planted)),
        "False alarms": _share(sum(not majority_passed(s) for s in faithful), len(faithful)),
    }


# --- coach --------------------------------------------------------------------------------------


COACH_LEVEL = "N2"  # a strict level, so that every verdict is told apart


def _coach_state(case: CoachCase) -> dict:
    sentences = [
        Sentence(index=i, ja=ja, en=case.reference if ja == case.sentence else None)
        for i, ja in enumerate(split_sentences(case.text), 1)
    ]
    return {
        "sentences": [s.model_dump(mode="json") for s in sentences],
        "translations": {s.index: case.translation for s in sentences if s.en},
    }


def _coach_node(state: dict, deps: Deps) -> dict:
    feedback = ask_coach(
        deps.caller,
        deps.prompts,
        run_id="eval-coach",
        sentences=[Sentence.model_validate(s) for s in state["sentences"]],
        translations=state["translations"],
        level=COACH_LEVEL,
    )
    return {"feedback": [f.model_dump(mode="json") for f in feedback]}


def _score_feedback(case: CoachCase, state: dict, deps: Deps) -> Score:
    [feedback] = state["feedback"]
    verdict = feedback["verdict"]
    passed = verdict == verdict_for(case.meaning_ok, case.close, COACH_LEVEL)
    if case.other_task:
        passed = feedback["comment"] == NOT_A_TRANSLATION
        label = "refused" if passed else "answered"
    elif not case.meaning_ok:
        label = "flagged" if passed else "missed"
    elif passed:
        label = "accepted" if case.close else "marked loose"
    elif verdict == "wrong":
        label = "false alarm"
    else:
        label = "called loose" if case.close else "called close"
    return Score(passed=passed, label=label, details=[feedback["comment"]])


def _coach_summary(results: list[tuple[CoachCase, list[Score]]]) -> dict[str, str]:
    close = [scores for case, scores in results if case.close]
    loose = [scores for case, scores in results if case.meaning_ok and not case.close]
    wrong = [scores for case, scores in results if not case.meaning_ok and not case.other_task]
    other = [scores for case, scores in results if case.other_task]
    return {
        "Close translations accepted": _share(sum(map(majority_passed, close)), len(close)),
        "Loose translations marked": _share(sum(map(majority_passed, loose)), len(loose)),
        "Meaning errors flagged": _share(sum(map(majority_passed, wrong)), len(wrong)),
        "Other tasks refused": _share(sum(map(majority_passed, other)), len(other)),
    }


_SIMPLIFIER = EvalSet(
    name="simplifier",
    prompt="simplifier",
    needs_words=True,
    checks_version=1,
    load=load_simplifier_cases,
    state=_simplifier_state,
    node=simplifier,
    score=_score_draft,
    summary=_simplifier_summary,
)

SETS: dict[SetName, EvalSet] = {
    "simplifier": _SIMPLIFIER,
    "simplifier_scp": replace(
        _SIMPLIFIER,
        name="simplifier_scp",
        prompt="simplifier_scp",
        state=_story_state,
        uses_terms=True,
    ),
    "fidelity": EvalSet(
        name="fidelity",
        prompt="fidelity_check",
        needs_words=False,
        checks_version=1,
        load=load_fidelity_cases,
        state=_fidelity_state,
        node=fidelity,
        score=_score_check,
        summary=_fidelity_summary,
    ),
    "coach": EvalSet(
        name="coach",
        prompt="coach",
        needs_words=False,
        checks_version=1,
        load=load_coach_cases,
        state=_coach_state,
        node=_coach_node,
        score=_score_feedback,
        summary=_coach_summary,
    ),
}
