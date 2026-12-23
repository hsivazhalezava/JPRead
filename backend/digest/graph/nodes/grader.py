"""Level grader: code checks first; the LLM (lite) checks grammar and unlisted words only if
the code stage passes (docs/areas/level.md)."""

from __future__ import annotations

from digest.grading.grammar import is_known
from digest.grading.levels import LEVEL_NUM, steps_above
from digest.grading.rules import GradeReport, grade_code
from digest.graph.deps import Deps
from digest.graph.state import GrammarCheck, LessonState
from digest.prompts import fence


def _harder(a: str | None, b: str | None) -> str | None:
    if a is None or b is None:
        return a or b
    return a if LEVEL_NUM[a] < LEVEL_NUM[b] else b


def grade_latest(state: LessonState, deps: Deps) -> GradeReport:
    """Grade the latest draft with the code checks only. Also used by the evaluation.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        The report of the code stage.
    """
    draft = state["drafts"][-1]
    return grade_code(
        draft["text"],
        state["source_text"],
        state["target_level"],
        deps.words,
        stretch_words=deps.settings.stretch_words,
        hard_words=deps.settings.hard_words,
        max_unlisted_share=deps.settings.max_unlisted_share,
        full_length_chars=deps.settings.full_length_chars,
        topic_words=draft.get("topic_words", []),
        terms=deps.terms(state),
    )


def grader(state: LessonState, deps: Deps) -> dict:
    """Grade the latest draft: code checks, then the LLM if those pass.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the grade reports and repair count.

    Raises:
        LLMError: If the LLM call fails.
    """
    level = state["target_level"]
    draft = state["drafts"][-1]
    reports = list(state.get("grade_reports", []))
    repairs_used = state.get("repairs_used", 0)

    report = grade_latest(state, deps)

    if report.passed:
        system, user = deps.prompts.grammar_check.render(
            level=level,
            unlisted="\n".join(report.unlisted_words) or "(none)",
            draft=fence(draft["text"]),
        )

        def validate(out: GrammarCheck) -> list[str]:
            return [
                f"phrase {g.phrase!r} does not appear in the draft"
                for g in out.offending_grammar
                if g.phrase not in draft["text"]
            ]

        result = deps.caller.call(
            node="grammar_check",
            run_id=state["run_id"],
            system=system,
            user=user,
            schema=GrammarCheck,
            repairs_left=deps.repairs_left({"repairs_used": repairs_used}),
            validator=validate,
        )
        repairs_used += result.repairs_used
        check = result.output
        # The prompt asks for grammar above the target only, but the model also lists easier ones.
        above = [g for g in check.offending_grammar if steps_above(g.level, level) > 0]
        known = [g for g in above if is_known(g.pattern, deps.known_grammar)]
        grammar = [g for g in above if g not in known]
        problems = []
        if grammar:
            problems.append(
                f"Grammar above {level}; rewrite these phrases: "
                + "; ".join(
                    f'"{g.phrase}" ({g.pattern}, {g.level}) -> {g.suggestion}' for g in grammar
                )
            )
        # Only a warning: how many unlisted words a draft may have is decided by the code stage.
        # The model sometimes adds words we did not ask about, mostly names.
        hard_unlisted = [w for w in check.hard_unlisted_words if w in report.unlisted_words]
        warnings = list(report.warnings)
        if hard_unlisted:
            warnings.append("Hard words without a JLPT level: " + ", ".join(hard_unlisted))
        report = GradeReport(
            **{
                **report.model_dump(),
                "passed": not problems,
                "stage": "llm",
                "estimated_level": _harder(report.estimated_level, check.estimated_level),
                "offending_grammar": [g.model_dump() for g in grammar],
                "known_grammar": [g.model_dump() for g in known],
                "hard_unlisted_words": hard_unlisted,
                "problems": problems,
                "warnings": warnings,
            }
        )

    deps.progress(
        f"grader: draft {draft['index']} {report.verdict} (stage {report.stage}, "
        f"about {report.estimated_level}, coverage {report.coverage:.0%}, "
        f"unlisted {report.unlisted_share:.0%}, "
        f"length {report.length_ratio:.0%})"
    )
    for problem in report.problems:
        deps.progress(f"  - {problem}")
    if report.length_note:
        deps.progress(f"  ? {report.length_note}")
    for warning in report.warnings:
        deps.progress(f"  ? {warning}")
    reports.append(report.model_dump(mode="json"))
    return {"grade_reports": reports, "repairs_used": repairs_used}
