"""Level grader: code checks first; the LLM (lite) checks grammar and unlisted words only if
the code stage passes (docs/areas/level.md)."""

from __future__ import annotations

from digest.grading.grammar import distinct_patterns, is_known
from digest.grading.levels import LEVEL_NUM, steps_above
from digest.grading.rules import GradeReport, GrammarIssue, grade_code
from digest.graph.deps import Deps
from digest.graph.nodes.guardrail import facts_passed
from digest.graph.state import GrammarCheck, LessonState
from digest.prompts import fence


def _harder(a: str | None, b: str | None) -> str | None:
    if a is None or b is None:
        return a or b
    return a if LEVEL_NUM[a] < LEVEL_NUM[b] else b


def _rewrites(issues: list[GrammarIssue]) -> str:
    return "; ".join(f'"{g.phrase}" ({g.pattern}, {g.level}) -> {g.suggestion}' for g in issues)


def _over_grammar_limit(
    above: list[GrammarIssue], target: str, limit: int
) -> tuple[list[GrammarIssue], list[str]]:
    """Grammar that fails a draft, and the problems to send back. Up to limit different patterns
    may be one level above the target, and none higher."""
    next_level = [g for g in above if steps_above(g.level, target) == 1]
    offending = [g for g in above if g not in next_level]
    problems = []
    if offending:
        problems.append(f"Grammar above {target}; rewrite these phrases: {_rewrites(offending)}")
    count = len(distinct_patterns(g.pattern for g in next_level))
    if count > limit:
        problems.append(
            f"Too many grammar patterns one level above {target}: {count} different, at most "
            f"{limit} allowed. Rewrite at least {count - limit} of: {_rewrites(next_level)}"
        )
        offending += next_level
    return offending, problems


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
        known=deps.known_words,
    )


def grader(state: LessonState, deps: Deps) -> dict:
    """Grade the latest draft: code checks, then the LLM if those pass.

    The LLM is not asked about a last draft that failed the guardrail. It cannot be published, and
    no other draft would use the answer.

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
    number = len(state["drafts"])
    useful = number < deps.settings.max_drafts or facts_passed(state, number - 1)

    if report.passed and useful:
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
        new = [g for g in above if g not in known]
        grammar, problems = _over_grammar_limit(new, level, deps.settings.stretch_grammar)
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
                "next_level_grammar": [g.model_dump() for g in new if g not in grammar],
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
