"""Run an evaluation set on one model, and continue it on another day (docs/areas/evaluation.md).

Every finished attempt is saved with the node's output. The key is a hash of the rendered prompt,
the output schema and checks, the output limits and the thinking level: an unchanged case is never
sent twice, and a changed prompt never reuses an old answer, also when its version was not raised.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn

from pydantic import BaseModel

from digest.config import STEPS, ConfigError, ModelSpec, Profile, Settings, StepModel
from digest.evals.report import (
    Baseline,
    CaseResult,
    HistoryRow,
    Report,
    add_to_history,
    baseline_path,
    changed,
    grading_hash,
    load_baseline,
    not_compared,
    regressions,
    write_report,
)
from digest.evals.sets import SETS, EvalSet, Score, SetName
from digest.grading.terms import load_terms
from digest.grading.wordlist import WordList
from digest.graph.deps import Deps
from digest.llm.budget import Budget, Reservation
from digest.llm.caller import LLMCaller
from digest.llm.errors import Blocked, InvalidOutput, LimitReached, LLMError, Transient
from digest.llm.factory import LLMClient, build_client
from digest.prompts import Prompt, Prompts
from digest.runner import build_speech, build_tracer
from digest.tracing import Tracer

# Requests a day that an evaluation leaves for lessons. A worst-case lesson needs 9
# (docs/areas/llm.md).
KEEP_REQUESTS = 10
# Attempts at a case whose result differs from the baseline, before it counts as changed.
CONFIRM_ATTEMPTS = 3
# Cases in a row that get no answer, with the caller's retries, before it counts as an outage.
OUTAGE_CASES = 3


class SavedAttempt(BaseModel):
    case: str
    attempt: int  # from 1
    key: str
    prompt: str  # name@version
    update: dict | None  # state update of the node
    error: str | None = None  # set when the output could not be used, also after the repair
    created_at: str


class AttemptStore:
    """Finished attempts of one set on one model, one JSON object per line."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._saved: dict[tuple[str, int, str], SavedAttempt] = {}
        if path.exists():
            # Not splitlines(), which also splits at characters that JSON leaves unescaped.
            *lines, cut_off = path.read_bytes().split(b"\n")
            for line in lines:
                self._index(SavedAttempt.model_validate_json(line))
            if cut_off:  # by a killed process: drop it, or the next attempt would be added to it
                os.truncate(path, path.stat().st_size - len(cut_off))

    def _index(self, saved: SavedAttempt) -> None:
        self._saved[saved.case, saved.attempt, saved.key] = saved

    def get(self, case: str, attempt: int, key: str) -> SavedAttempt | None:
        """Find a finished attempt.

        Args:
            case: Case id.
            attempt: Number of the attempt, from 1.
            key: Hash of the request.

        Returns:
            The attempt, or None if it has not been made.
        """
        return self._saved.get((case, attempt, key))

    def add(self, saved: SavedAttempt) -> None:
        """Save a finished attempt.

        Args:
            saved: The attempt.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as f:
            f.write(saved.model_dump_json() + "\n")
        self._index(saved)


class _Request(Exception):
    """Carries the request a node was about to make."""

    def __init__(self, key: str) -> None:
        self.key = key


class _KeyReader:
    """Stands in for the caller to learn what a node would send, without sending it."""

    def __init__(self, settings: Settings, checks_version: int) -> None:
        self._settings = settings
        self._checks_version = checks_version

    def call(
        self,
        *,
        node: str,
        system: str,
        user: str,
        schema: type[BaseModel],
        repairs_left: int,
        **_: object,
    ) -> NoReturn:
        step = self._settings.step(node)
        request = [
            system,
            user,
            schema.model_json_schema(),
            self._checks_version,
            step.spec.max_output_tokens,
            repairs_left,
            step.thinking,
        ]
        text = json.dumps(request, sort_keys=True)
        raise _Request(hashlib.sha256(text.encode()).hexdigest()[:16])


def _request_key(eval_set: EvalSet, case: Any, deps: Deps) -> str:
    reader = _KeyReader(deps.settings, eval_set.checks_version)
    try:
        eval_set.node(eval_set.state(case), replace(deps, caller=reader))
    except _Request as r:
        return r.key
    raise AssertionError(f"The {eval_set.name} node made no LLM call")


class _RequestLimitReached(LLMError):
    """The evaluation has used the requests it was allowed."""


class _EvalBudget(Budget):
    """The app's budget, with a limit on the requests of this evaluation.

    Counted here and not by day, because the day can change during a run.
    """

    def __init__(
        self, conn: sqlite3.Connection, settings: Settings, max_requests: int | None
    ) -> None:
        super().__init__(conn, settings)
        self._max_requests = max_requests
        self._sent = 0

    def reserve(self, **request: str | float | None) -> Reservation:
        if self._max_requests is not None and self._sent >= self._max_requests:
            raise _RequestLimitReached(f"The limit of {self._max_requests} requests was reached.")
        reservation = super().reserve(**request)
        if reservation.call_id is not None:
            self._sent += 1
        return reservation


def _find_model(settings: Settings, model: str) -> ModelSpec:
    for spec in settings.models.values():
        if model in (spec.name, spec.model):
            return spec
    raise ConfigError(f"No model {model!r} under llm.models in config.yaml.")


def eval_settings(settings: Settings, model: str | None) -> Settings:
    """Settings for an evaluation: one model for every step, a lower daily limit, and the prompts
    being worked on. A step that has the model in the main profile keeps its thinking level.

    The model decides the profile, and so the key and whether the requests are counted as spending:
    lite if it is the default model here, else main. So Helium runs as main, although lite checks
    grammar with it: its few free requests are for lessons.

    Args:
        settings: App settings.
        model: Model id or short name. Defaults to that of the lite profile, whichever is set.

    Returns:
        The changed settings.

    Raises:
        ConfigError: If the model, its key or its limit is not configured.
    """
    lite, main = settings.profiles[Profile.LITE], settings.profiles.get(Profile.MAIN, {})
    spec = _find_model(settings, model) if model else lite["coach"].spec
    profile = Profile.LITE if spec == lite["coach"].spec else Profile.MAIN
    limits = replace(settings, profile=profile).limit_for(spec.model)
    allowed = max(0, limits.rpd - KEEP_REQUESTS)
    own = {name: step for name, step in main.items() if step.spec == spec}
    steps = {name: own.get(name, StepModel(spec)) for name in STEPS}
    changed_settings = replace(
        settings,
        profile=profile,
        profiles=dict.fromkeys(Profile, steps),
        limits={**settings.limits, spec.model: replace(limits, rpd=allowed)},
        free_limits={},  # the line above has the right one
        prompts_dir=settings.eval_prompts_dir or settings.prompts_dir,
    )
    changed_settings.require_llm()
    return changed_settings


@dataclass
class _Evaluation:
    """One run of `digest eval`."""

    eval_set: EvalSet
    deps: Deps
    store: AttemptStore
    prompt: Prompt
    progress: Callable[[str], None]
    stopped: str | None = None  # why no more requests are sent
    no_answer: dict[str, str] = field(default_factory=dict)  # error by case id, not tried again
    no_answer_in_a_row: int = 0

    @property
    def unfinished(self) -> str | None:
        """Why some attempts are missing, or None if all were made."""
        if self.stopped:
            return self.stopped
        return "; ".join(f"{case}: {error}" for case, error in self.no_answer.items()) or None

    def attempts(self, case: Any, first: int, last: int) -> list[Score]:
        """Scores of the attempts first to last, without those that could not be made."""
        found = (self._attempt(case, n) for n in range(first, last + 1))
        return [s for s in found if s is not None]

    def _attempt(self, case: Any, n: int) -> Score | None:
        key = _request_key(self.eval_set, case, self.deps)
        saved = self.store.get(case.id, n, key)
        if saved is None:
            if self.stopped or case.id in self.no_answer:
                return None
            saved = self._call(case, n, key)
            if saved is None:
                return None
            self.store.add(saved)
        score = self._score(case, saved)
        self.progress(f"{case.id} (attempt {n}): {score.label}")
        return score

    def _call(self, case: Any, n: int, key: str) -> SavedAttempt | None:
        state = self.eval_set.state(case)
        name = self.eval_set.name
        model = self.deps.settings.step("coach").spec.model  # the same for every step
        update, error = None, None
        try:
            with self.deps.tracer.run(
                name=f"eval-{name}",
                run_id=f"eval-{name}-{model}",
                tags=["eval", f"model:{model}", f"prompt:{self.prompt.tag}"],
                metadata={"case": case.id, "attempt": str(n)},
                input={"case": case.id},
            ):
                update = self.eval_set.node(state, self.deps)
        except (InvalidOutput, Blocked) as e:  # Blocked: the guardrail threw the answer away
            error = str(e)
        # The rest are not results of the model: the case is tried again next time.
        except (LimitReached, _RequestLimitReached) as e:
            self.stopped = str(e)
            return None
        except Transient as e:
            self.no_answer[case.id] = str(e)
            self.no_answer_in_a_row += 1
            if self.no_answer_in_a_row == OUTAGE_CASES:
                self.stopped = f"{OUTAGE_CASES} cases in a row got no answer. Last error: {e}"
            return None
        self.no_answer_in_a_row = 0
        return SavedAttempt(
            case=case.id,
            attempt=n,
            key=key,
            prompt=self.prompt.tag,
            update=update,
            error=error,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )

    def _score(self, case: Any, saved: SavedAttempt) -> Score:
        if saved.update is None:
            return Score(passed=False, label="invalid output", details=[saved.error or ""])
        state = {**self.eval_set.state(case), **saved.update}
        return self.eval_set.score(case, state, self.deps)


def run_set(
    settings: Settings,
    conn: sqlite3.Connection,
    name: SetName,
    *,
    repeats: int = 1,
    max_requests: int | None = None,
    save_baseline: bool = False,
    progress: Callable[[str], None] = print,
    client: LLMClient | None = None,
    tracer: Tracer | None = None,
    words: WordList | None = None,
    sleep: Callable[[float], None] | None = None,
) -> Report:
    """Run a set, or finish one that stopped, and write its report.

    The arguments after progress replace the real dependencies in tests.

    Args:
        settings: Settings from eval_settings.
        conn: App database connection, for the request budget.
        name: Set to run.
        repeats: Attempts at every case.
        max_requests: Requests this evaluation may use, besides the daily limit.
        save_baseline: Save the result as the baseline, after comparing it with the old one.
        progress: Receives progress messages.
        client: LLM client.
        tracer: Tracer.
        words: Word list.
        sleep: Used for rate limit and retry waits.

    Returns:
        The report, also when attempts are missing. No baseline is saved in that case.

    Raises:
        ValueError: If a case file is malformed.
        Fatal: If the provider refuses the request, for example because of a wrong key.
        WordDataMissing: If the set needs JMdict or the JLPT list and one is missing.
    """
    eval_set = SETS[name]
    target = settings.step("coach").spec  # the same for every step
    reports_dir = settings.eval_reports_dir(target.model)
    cases = eval_set.load(settings.evals_dir / "cases" / f"{name}.yaml")
    prompts = Prompts(settings.prompts_dir)
    prompt: Prompt = getattr(prompts, eval_set.prompt)
    baseline = load_baseline(reports_dir, name, target.model)
    tracer = tracer or build_tracer(settings)
    if words is None:
        words = WordList.load(settings) if eval_set.needs_words else WordList.from_entries([])
    terms = load_terms(settings.scp_terms_path)
    graded_terms = terms if eval_set.uses_terms else None
    grading = grading_hash(settings, words, graded_terms) if eval_set.needs_words else ""

    with ExitStack() as stack:
        stack.callback(tracer.flush)
        if client is None:
            client = build_client(settings, target)
            stack.callback(client.close)
        deps = Deps(
            settings=settings,
            conn=conn,
            caller=LLMCaller(
                settings,
                _EvalBudget(conn, settings, max_requests),
                {target.name: client},
                tracer,
                on_wait=progress,
                **({"sleep": sleep} if sleep else {}),
            ),
            words=words,
            prompts=prompts,
            tracer=tracer,
            speech=stack.enter_context(build_speech(settings)),  # required by Deps, not used
            lesson_date="",
            scp_terms=terms,
        )
        store = AttemptStore(settings.eval_results_dir / f"{name}.{target.model}.jsonl")
        evaluation = _Evaluation(eval_set, deps, store, prompt, progress)
        # All cases once before any of them again, so a run that stops early covers more cases.
        scores: dict[str, list[Score]] = {c.id: [] for c in cases}
        for n in range(1, repeats + 1):
            for case in cases:
                scores[case.id] += evaluation.attempts(case, n, n)
        results = [CaseResult.of(c, scores[c.id]) for c in cases]
        for i, case in enumerate(cases):
            if scores[case.id] and changed(results[i], baseline, grading):
                scores[case.id] += evaluation.attempts(case, repeats + 1, CONFIRM_ATTEMPTS)
                results[i] = CaseResult.of(case, scores[case.id])

    report = Report(
        set=name,
        model=target.model,
        prompt=prompt.tag,
        grading_hash=grading,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        summary=eval_set.summary([(c, scores[c.id]) for c in cases if scores[c.id]]),
        cases=results,
        unfinished=evaluation.unfinished,
    )
    report.worse = regressions(report, baseline)
    report.not_compared = not_compared(report, baseline)
    report.saved_as_baseline = save_baseline and report.unfinished is None
    if report.saved_as_baseline:
        path = baseline_path(reports_dir, name, target.model)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(Baseline.of(report).model_dump_json(indent=2) + "\n", encoding="utf-8")
        progress(f"Baseline saved: {path}")
    if report.unfinished is None:
        prompt_text = prompt.system + prompt.user.template
        add_to_history(reports_dir, HistoryRow.of(report, prompt_text, repeats))
    write_report(reports_dir, report, baseline, CONFIRM_ATTEMPTS)
    return report
