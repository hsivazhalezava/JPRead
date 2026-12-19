"""Baselines, the Markdown report of an evaluation, and the history of all of them."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from digest.config import Settings
from digest.evals.sets import Score, SetName, majority_passed
from digest.grading.wordlist import WordList

# Never sent to the model or scored, so editing them does not make it another case.
_NOT_MEASURED = {"covers": True, "source": {"author": True, "url": True, "licence": True}}


class CaseResult(BaseModel):
    """A case with all its attempts. No article or draft text, since baselines are in Git."""

    id: str
    case_hash: str  # a case edited since the baseline is not compared with it
    passed: int
    attempts: int
    label: str  # of the first attempt that agrees with the verdict
    details: list[str] = []

    @property
    def ok(self) -> bool:
        """Verdict of the attempts.

        Returns:
            True if more than half of them passed.
        """
        return 2 * self.passed > self.attempts

    @classmethod
    def of(cls, case: Any, scores: list[Score]) -> CaseResult:
        """Put the attempts at a case together.

        Args:
            case: The case.
            scores: Scores of its attempts. Empty if none was made.

        Returns:
            The result.
        """
        verdict = majority_passed(scores)
        shown = next((s for s in scores if s.passed == verdict), None)
        return cls(
            id=case.id,
            case_hash=_hash(case.model_dump_json(exclude=_NOT_MEASURED), 16),
            passed=sum(s.passed for s in scores),
            attempts=len(scores),
            label=shown.label if shown else "not run",
            details=shown.details if shown else [],
        )


class Report(BaseModel):
    set: SetName
    model: str
    prompt: str  # name@version
    grading_hash: str  # of the settings and word list used for scoring, "" if there are none
    created_at: str
    summary: dict[str, str]
    cases: list[CaseResult]
    unfinished: str | None  # why attempts are missing, also ones that confirm a change
    worse: list[str] = []  # ids of the cases that passed in the baseline and fail now
    not_compared: str | None = None  # which cases could not be compared with the baseline, and why
    saved_as_baseline: bool = False


class HistoryRow(BaseModel):
    """One evaluation in evals/history.csv.

    Rows can be compared when set, model, cases_hash and grading_hash are the same.
    """

    date: str
    set: SetName
    model: str
    prompt: str  # name@version
    prompt_hash: str  # tells two prompts with the same version apart
    cases_hash: str  # changes when a case is added, removed or edited
    grading_hash: str  # changes with the grading settings or the word list
    attempts: int  # at every case
    passed: int
    cases: int
    scores: str

    @classmethod
    def of(cls, report: Report, prompt_text: str, attempts: int) -> HistoryRow:
        """Summarise a report.

        Args:
            report: A finished report.
            prompt_text: The whole prompt.
            attempts: Attempts asked for at every case.

        Returns:
            The row.
        """
        return cls(
            date=report.created_at,
            set=report.set,
            model=report.model,
            prompt=report.prompt,
            prompt_hash=_hash(prompt_text, 8),
            cases_hash=_hash("".join(c.id + c.case_hash for c in report.cases), 8),
            grading_hash=report.grading_hash,
            attempts=attempts,
            passed=sum(c.ok for c in report.cases),
            cases=len(report.cases),
            scores="; ".join(f"{k}: {v}" for k, v in report.summary.items()),
        )


class Baseline(BaseModel):
    prompt: str
    grading_hash: str
    created_at: str
    summary: dict[str, str]
    cases: dict[str, CaseResult]  # by case id

    @classmethod
    def of(cls, report: Report) -> Baseline:
        """Keep the part of a report that later runs are compared with.

        Args:
            report: A finished report.

        Returns:
            The baseline. Details are left out: they quote the drafts.
        """
        return cls(
            prompt=report.prompt,
            grading_hash=report.grading_hash,
            created_at=report.created_at,
            summary=report.summary,
            cases={c.id: c.model_copy(update={"details": []}) for c in report.cases},
        )


def baseline_path(evals_dir: Path, name: SetName, model: str) -> Path:
    """Where the baseline of a set on a model is.

    Args:
        evals_dir: The evals directory.
        name: Set.
        model: Model id.

    Returns:
        The path.
    """
    return evals_dir / "baselines" / f"{name}.{model}.json"


def load_baseline(evals_dir: Path, name: SetName, model: str) -> Baseline | None:
    """Read a baseline.

    Args:
        evals_dir: The evals directory.
        name: Set.
        model: Model id.

    Returns:
        The baseline, or None if none was saved.
    """
    path = baseline_path(evals_dir, name, model)
    return Baseline.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None


def grading_hash(settings: Settings, words: WordList, terms: dict[str, str] | None = None) -> str:
    """Hash of everything outside the code that decides how a draft is graded.

    Args:
        settings: Settings, for the thresholds.
        words: The word list.
        terms: SCP terms, for a set of stories.

    Returns:
        The hash.
    """
    graded_with = [
        settings.stretch_words,
        settings.hard_words,
        settings.max_unlisted_share,
        settings.full_length_chars,
        words.by_form,
        # WordList.load adds these in no fixed order.
        {reading: sorted(entries) for reading, entries in words.by_reading.items()},
        sorted(words.common),
        words.suffixes,
        words.prefixes,
    ]
    if terms:
        graded_with.append(sorted(terms))
    return _hash(json.dumps(graded_with, sort_keys=True), 8)


def changed(result: CaseResult, baseline: Baseline | None, grading: str) -> bool:
    """Whether a case has another verdict than in the baseline.

    Args:
        result: Result now.
        baseline: The baseline, if there is one.
        grading: Grading hash of the result.

    Returns:
        False also for a case that was not run, is new, or was edited since the baseline, and
        for every case if the grading changed.
    """
    old = baseline.cases.get(result.id) if baseline else None
    return (
        old is not None
        and baseline.grading_hash == grading
        and old.case_hash == result.case_hash
        and result.attempts > 0
        and old.ok != result.ok
    )


def regressions(report: Report, baseline: Baseline | None) -> list[str]:
    """Cases that passed in the baseline and fail now.

    Args:
        report: The report.
        baseline: The baseline, if there is one.

    Returns:
        Their ids.
    """
    return [c.id for c in report.cases if changed(c, baseline, report.grading_hash) and not c.ok]


def not_compared(report: Report, baseline: Baseline | None) -> str | None:
    """Say which cases the regression check leaves out.

    Args:
        report: The report.
        baseline: The baseline, if there is one.

    Returns:
        The message, or None if every case can be compared or there is no baseline.
    """
    if baseline is None:
        return None
    if baseline.grading_hash != report.grading_hash:
        return (
            "The grading settings or the word list changed since the baseline, "
            "so no case is compared with it."
        )
    new = [
        c.id
        for c in report.cases
        if c.id not in baseline.cases or baseline.cases[c.id].case_hash != c.case_hash
    ]
    return f"New or edited since the baseline, not compared: {', '.join(new)}" if new else None


def _hash(text: str, length: int) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:length]


def add_to_history(evals_dir: Path, row: HistoryRow) -> bool:
    """Add a row to evals/history.csv, unless it repeats the last one of its set and model.

    Args:
        evals_dir: The evals directory.
        row: The row.

    Returns:
        False if nothing was added: the saved results were only read again.
    """
    path = evals_dir / "history.csv"
    new = {k: str(v) for k, v in row.model_dump(mode="json").items()}
    exists = path.exists()
    if exists:
        with path.open(encoding="utf-8", newline="") as f:
            same = [r for r in csv.DictReader(f) if (r["set"], r["model"]) == (row.set, row.model)]
        if same and {**same[-1], "date": ""} == {**new, "date": ""}:
            return False
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(new), lineterminator="\n")
        if not exists:
            writer.writeheader()
        writer.writerow(new)
    return True


def write_report(
    evals_dir: Path, report: Report, baseline: Baseline | None, confirm_attempts: int
) -> Path:
    """Write the report as Markdown, replacing the last one of the same set and model.

    Args:
        evals_dir: The evals directory.
        report: The report.
        baseline: Baseline to compare with, if there is one.
        confirm_attempts: Attempts a changed case needs before the change is certain.

    Returns:
        The file.
    """
    path = report_path(evals_dir, report.set, report.model)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_markdown(report, baseline, confirm_attempts), encoding="utf-8")
    return path


def report_path(evals_dir: Path, name: SetName, model: str) -> Path:
    """Where the last report of a set on a model is.

    Args:
        evals_dir: The evals directory.
        name: Set.
        model: Model id.

    Returns:
        The path.
    """
    return evals_dir / "reports" / f"{name}.{model}.md"


def _markdown(report: Report, baseline: Baseline | None, confirm_attempts: int) -> str:
    run = sum(c.attempts > 0 for c in report.cases)
    lines = [
        f"# {report.set.capitalize()} set on {report.model}",
        "",
        f"{report.created_at}, prompt {report.prompt}, {run} of {len(report.cases)} cases run.",
        "",
    ]
    if report.unfinished:
        lines += [f"Not finished, run the same command again to continue: {report.unfinished}", ""]
    if report.saved_as_baseline:
        against = ", compared here with the one it replaced" if baseline else ""
        lines += [f"Saved as the baseline{against}.", ""]
    lines += _summary_table(report, baseline)
    if baseline:
        lines += _changes(report, baseline, confirm_attempts)
    lines += ["## Cases", "", "| Case | Passed | Result |", "|---|---|---|"]
    lines += [f"| {c.id} | {c.passed} of {c.attempts} | {c.label} |" for c in report.cases]
    lines.append("")
    for c in report.cases:
        if c.details and not c.ok:
            lines += [f"### {c.id}: {c.label}", "", *(f"- {d}" for d in c.details), ""]
    return "\n".join(lines)


def _summary_table(report: Report, baseline: Baseline | None) -> list[str]:
    if baseline is None:
        rows = ["| | Result |", "|---|---|"]
        return [*rows, *(f"| {k} | {v} |" for k, v in report.summary.items()), ""]
    rows = [f"| | Now | Baseline ({baseline.prompt}) |", "|---|---|---|"]
    rows += [f"| {k} | {v} | {baseline.summary.get(k, '-')} |" for k, v in report.summary.items()]
    return [*rows, ""]


def _changes(report: Report, baseline: Baseline, confirm_attempts: int) -> list[str]:
    lines = ["## Changed from the baseline", ""]
    found = [c for c in report.cases if changed(c, baseline, report.grading_hash)]
    if report.not_compared:
        lines += [report.not_compared, ""]
    if not found and baseline.grading_hash == report.grading_hash:
        lines.append("No case changed.")
    for c in found:
        kind = "better" if c.ok else "**worse**"
        unsure = "" if c.attempts >= confirm_attempts else ", not confirmed yet"
        lines.append(
            f"- {c.id}: {kind}, {baseline.cases[c.id].label} -> {c.label} "
            f"({c.passed} of {c.attempts} attempts passed{unsure})"
        )
    return [*lines, ""]
