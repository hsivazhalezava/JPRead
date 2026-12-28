from __future__ import annotations

import csv
import itertools
import shutil
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
import yaml
from typer.testing import CliRunner

from digest import cli
from digest.config import (
    REPO_ROOT,
    STEPS,
    ConfigError,
    ModelLimits,
    Profile,
    Settings,
    StepModel,
)
from digest.evals.cases import load_coach_cases, load_fidelity_cases, load_simplifier_cases
from digest.evals.report import (
    Report,
    baseline_path,
    grading_hash,
    load_baseline,
    report_path,
)
from digest.evals.run import (
    KEEP_REQUESTS,
    OUTAGE_CASES,
    AttemptStore,
    SavedAttempt,
    eval_settings,
    run_set,
)
from digest.evals.sets import SETS, SetName, points_at
from digest.grading.facts import check_facts
from digest.grading.known import NONE_KNOWN
from digest.grading.wordlist import WordList
from digest.graph.deps import Deps
from digest.graph.state import FidelityIssue
from digest.llm.errors import Fatal, Transient
from digest.llm.guard import check_input
from digest.tracing import Tracer
from tests.conftest import FAITHFUL, SOURCE_TEXT, FakeClient
from tests.graph_helpers import EASY, HARD

LITE = "gemini-3.5-flash-lite"
SOURCE = {
    "title": "新型電車を公開",
    "author": "Wikinews contributors",
    "url": "https://ja.wikinews.org/wiki/test",
    "published_on": "2012-10-21",
    "licence": "CC-BY-4.0",
    "text": SOURCE_TEXT,
}
NOT_SHOWN = {
    "issues": [
        {
            "kind": "claim",
            "source_quote": "報道陣に公開した",
            "draft_quote": "公開しなかった",
            "explanation": "It was shown.",
        }
    ]
}


def simplifier_case(case_id: str) -> dict:
    """A case of the simplifier set, as in the YAML file.

    Args:
        case_id: Case id.

    Returns:
        The case.
    """
    return {"id": case_id, "level": "N3", "covers": "test", "source": SOURCE}


TRAIN_SOURCE = (
    "日本の鉄道会社は新しい電車の試験走行を報道陣に公開した。最高時速は三百二十キロである。"
)
FIDELITY_PAIR = {
    "id": "train",
    "error": "negation",
    "original": "日本の鉄道会社は新しい電車の試験走行を報道陣に公開した。",
    "planted": "日本の鉄道会社は新しい電車の試験走行を報道陣に公開しなかった。",
    "note": "It was shown.",
    "draft": "{sentence}電車はとても速い。",
    "source": {**SOURCE, "text": TRAIN_SOURCE},
}


@pytest.fixture
def eval_dir(settings: Settings, tmp_path: Path) -> Settings:
    """Settings with small evaluation sets, a copy of the prompts, and no per-minute limit.

    Args:
        settings: Test settings.
        tmp_path: Temporary directory.

    Returns:
        The settings.
    """
    cases = tmp_path / "evals" / "cases"
    cases.mkdir(parents=True)
    simplifier = [simplifier_case("one"), simplifier_case("two")]
    (cases / "simplifier.yaml").write_text(yaml.safe_dump(simplifier), encoding="utf-8")
    (cases / "fidelity.yaml").write_text(yaml.safe_dump([FIDELITY_PAIR]), encoding="utf-8")
    shutil.copytree(settings.prompts_dir, tmp_path / "prompts")
    return replace(
        settings,
        evals_dir=tmp_path / "evals",
        prompts_dir=tmp_path / "prompts",
        limits={m: replace(lim, rpm=None) for m, lim in settings.limits.items()},
    )


def edit_prompt(settings: Settings, name: str) -> None:
    """Change a prompt without raising its version.

    Args:
        settings: Settings from eval_dir.
        name: Name of the prompt file.
    """
    path = settings.prompts_dir / f"{name}.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nBe brief.", encoding="utf-8")


def write_cases(settings: Settings, name: SetName, cases: list[dict]) -> None:
    """Replace the cases of a set.

    Args:
        settings: Settings from eval_dir.
        name: Set.
        cases: The cases, as in the YAML file.
    """
    path = settings.evals_dir / "cases" / f"{name}.yaml"
    path.write_text(yaml.safe_dump(cases), encoding="utf-8")


Evaluate = Callable[..., tuple[Report, FakeClient]]


@pytest.fixture
def evaluate(eval_dir: Settings, conn: sqlite3.Connection, words: WordList) -> Evaluate:
    """Runs a set on Flash-Lite with scripted responses.

    Args:
        eval_dir: Settings with the small sets.
        conn: App database.
        words: Small word list.

    Returns:
        A function returning the report and the client. Responses are used in order.
    """

    def run(
        name: SetName,
        responses: list[object],
        *,
        settings: Settings = eval_dir,
        **options: object,
    ) -> tuple[Report, FakeClient]:
        schema = {
            "simplifier": "SimplifiedText",
            "fidelity": "FidelityCheck",
            "coach": "CoachAnswer",
        }[name]
        client = FakeClient("gemini", LITE, script={schema: responses})
        report = run_set(
            eval_settings(settings, LITE),
            conn,
            name,
            progress=lambda m: None,
            client=client,
            tracer=Tracer(),
            words=words,
            sleep=lambda s: None,
            **options,
        )
        return report, client

    return run


def results(report: Report) -> dict[str, str]:
    """Label of each case.

    Args:
        report: The report.

    Returns:
        Labels by case id.
    """
    return {c.id: c.label for c in report.cases}


# --- simplifier set -----------------------------------------------------------------------------


def test_first_drafts_are_checked_by_the_guardrail_and_the_code_grader(evaluate: Evaluate) -> None:
    report, client = evaluate("simplifier", [EASY, HARD])
    assert results(report) == {"one": "passed", "two": "level failed"}
    assert report.summary["First drafts that pass"] == "1 of 2"
    assert len(client.calls) == 2  # no grammar check, which would need a second request


def test_finished_cases_are_not_sent_again(evaluate: Evaluate) -> None:
    first, _ = evaluate("simplifier", [EASY, HARD])
    second, client = evaluate("simplifier", [])
    assert client.calls == []
    assert results(second) == results(first)


def test_a_changed_prompt_is_measured_again_without_a_new_version(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("simplifier", [EASY, EASY])
    edit_prompt(eval_dir, "simplifier")
    _, client = evaluate("simplifier", [EASY, EASY])
    assert len(client.calls) == 2


def test_request_limit_stops_the_run_and_the_next_one_finishes_it(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    first, _ = evaluate("simplifier", [EASY], max_requests=1)
    assert results(first) == {"one": "passed", "two": "not run"}
    assert first.unfinished
    assert "1 of 2 cases run" in report_path(eval_dir.evals_dir, first.set, LITE).read_text()

    second, client = evaluate("simplifier", [HARD])
    assert results(second) == {"one": "passed", "two": "level failed"}
    assert second.unfinished is None and len(client.calls) == 1


def test_request_limit_holds_when_the_day_changes_during_the_run(
    evaluate: Evaluate, monkeypatch: pytest.MonkeyPatch
) -> None:
    days = itertools.count()
    monkeypatch.setattr("digest.llm.budget.budget_day", lambda now: f"day {next(days)}")
    report, client = evaluate("simplifier", [EASY] * 6, repeats=3, max_requests=2)
    assert len(client.calls) == 2
    assert "limit of 2 requests" in report.unfinished


def test_output_that_stays_invalid_is_a_failed_case(evaluate: Evaluate) -> None:
    report, _ = evaluate("simplifier", ["no json", "no json", EASY])
    assert results(report) == {"one": "invalid output", "two": "passed"}
    _, client = evaluate("simplifier", [])
    assert client.calls == []


@pytest.mark.parametrize("change", ["max_output_tokens", "max_repairs_per_run", "checks"])
def test_changed_limits_and_checks_are_measured_again(
    evaluate: Evaluate, eval_dir: Settings, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    evaluate("simplifier", ["no json", "no json", EASY])
    changed = eval_dir
    if change == "checks":
        monkeypatch.setitem(SETS, "simplifier", replace(SETS["simplifier"], checks_version=99))
    elif change == "max_output_tokens":
        spec = replace(eval_dir.models["lite"], max_output_tokens=9999)
        changed = replace(eval_dir, models={"lite": spec})
    else:
        changed = replace(eval_dir, max_repairs_per_run=1)
    report, client = evaluate("simplifier", [EASY, EASY], settings=changed)
    assert results(report) == {"one": "passed", "two": "passed"}
    assert len(client.calls) == 2


def test_an_outage_stops_the_run_and_is_not_a_result(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    names = [f"case{i}" for i in range(OUTAGE_CASES + 1)]
    write_cases(eval_dir, "simplifier", [simplifier_case(n) for n in names])
    report, client = evaluate("simplifier", [Transient("503")] * 3 * OUTAGE_CASES)
    assert set(results(report).values()) == {"not run"}
    assert len(client.calls) == 3 * OUTAGE_CASES  # with retries, and none for the last case
    report, _ = evaluate("simplifier", [EASY] * len(names))
    assert report.unfinished is None


def test_a_case_without_an_answer_does_not_block_the_others(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    report, client = evaluate(
        "simplifier", [*[Transient("504")] * 3, EASY, EASY], repeats=2, save_baseline=True
    )
    assert results(report) == {"one": "not run", "two": "passed"}
    assert len(client.calls) == 5  # the first case is not tried again in this run
    assert report.unfinished == "one: 504" and not report.saved_as_baseline


def saved_attempt(case: str, error: str) -> SavedAttempt:
    """An attempt to save.

    Args:
        case: Case id.
        error: Text to store.

    Returns:
        The attempt.
    """
    return SavedAttempt(
        case=case, attempt=1, key="k", prompt="p@1", update=None, error=error, created_at=""
    )


def test_unusual_line_breaks_in_an_answer_can_be_read_again(tmp_path: Path) -> None:
    path = tmp_path / "results.jsonl"
    saved = saved_attempt("one", "a\u2028b\u2029c\u0085d\re\nf")
    AttemptStore(path).add(saved)
    assert AttemptStore(path).get("one", 1, "k") == saved


def test_a_line_cut_off_by_a_killed_process_is_dropped(tmp_path: Path) -> None:
    path = tmp_path / "results.jsonl"
    AttemptStore(path).add(saved_attempt("one", "x"))
    whole = path.read_bytes()
    path.write_bytes(whole + '{"case":"電'.encode()[:-1])  # also in the middle of a character
    AttemptStore(path).add(saved_attempt("two", "y"))
    store = AttemptStore(path)
    assert store.get("one", 1, "k") and store.get("two", 1, "k")


# --- fidelity set -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("faithful", "planted", "expected", "caught", "alarms"),
    [
        (FAITHFUL, NOT_SHOWN, ("passed", "caught"), "1 of 1", "0 of 1"),
        (NOT_SHOWN, FAITHFUL, ("false alarm", "missed"), "0 of 1", "1 of 1"),
    ],
)
def test_planted_errors_and_false_alarms_are_counted(
    evaluate: Evaluate,
    faithful: dict,
    planted: dict,
    expected: tuple[str, str],
    caught: str,
    alarms: str,
) -> None:
    report, _ = evaluate("fidelity", [faithful, planted])
    assert tuple(results(report).values()) == expected
    assert report.summary == {"Errors caught": caught, "False alarms": alarms}


def test_a_problem_elsewhere_does_not_count_as_the_planted_error(evaluate: Evaluate) -> None:
    elsewhere = {
        "issues": [
            {
                "kind": "claim",
                "source_quote": "三百二十キロ",
                "draft_quote": "とても速い",
                "explanation": "The speed is missing.",
            }
        ]
    }
    report, _ = evaluate("fidelity", [FAITHFUL, elsewhere])
    assert results(report)["train/negation"] == "missed, other problem"


@pytest.mark.parametrize(
    ("draft_quote", "source_quote", "expected"),
    [
        ("公開しなかった。電車はとても", "", True),  # more than the sentence
        ("報道陣に公開しなかった", "", True),  # part of it
        ("", "試験走行を報道陣に公開した", True),  # only the source
        ("日木の鉄道会社は新しい電車の試験走行", "", True),  # 木 miscopied for 本
        ("日木の鉄道会社は新しい電重の試験走行を報導陣に公開しなかった", "", True),  # 3 typos
        ("電車はとても速い", "", False),
        ("電重はとても速い", "", False),  # miscopied, and about something else
        ("", "", False),
    ],
)
def test_points_at(eval_dir: Settings, draft_quote: str, source_quote: str, expected: bool) -> None:
    case = load_fidelity_cases(eval_dir.evals_dir / "cases" / "fidelity.yaml")[1]
    issue = FidelityIssue(
        kind="claim", draft_quote=draft_quote, source_quote=source_quote, explanation=""
    )
    assert points_at(issue, case) is expected


def test_a_short_quote_counts_also_if_it_is_in_the_text_earlier(eval_dir: Settings) -> None:
    sentence = "新しい電車は速い。"
    pair = {
        **FIDELITY_PAIR,
        "draft": sentence + FIDELITY_PAIR["draft"],
        "source": {**SOURCE, "text": sentence + TRAIN_SOURCE},
    }
    write_cases(eval_dir, "fidelity", [pair])
    case = load_fidelity_cases(eval_dir.evals_dir / "cases" / "fidelity.yaml")[1]
    for quotes in (("新しい電車", ""), ("", "新しい電車")):
        issue = FidelityIssue(
            kind="claim", draft_quote=quotes[0], source_quote=quotes[1], explanation=""
        )
        assert points_at(issue, case)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"original": "飛行機が飛んだ。"}, "in the source exactly once"),
        ({"draft": "電車はとても速い。"}, "{sentence} exactly once"),
        ({"planted": FIDELITY_PAIR["original"]}, "must differ"),
        ({"planted": ""}, "must differ"),
    ],
)
def test_planted_error_that_does_not_fit_the_texts_is_refused(
    tmp_path: Path, change: dict, message: str
) -> None:
    pair = {**FIDELITY_PAIR, **change}
    path = tmp_path / "fidelity.yaml"
    path.write_text(yaml.safe_dump([pair]), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_fidelity_cases(path)


# --- baseline -----------------------------------------------------------------------------------


def test_a_worse_case_is_tried_three_times_and_reported(
    evaluate: Evaluate, eval_dir: Settings, conn: sqlite3.Connection
) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN], save_baseline=True)
    # Attempt 2 and 3 of every case are new, so these differ from the saved first attempts.
    report, client = evaluate("fidelity", [FAITHFUL, FAITHFUL, FAITHFUL, FAITHFUL], repeats=3)
    assert len(client.calls) == 4
    assert results(report) == {"train/faithful": "passed", "train/negation": "missed"}
    text = report_path(eval_dir.evals_dir, report.set, LITE).read_text(encoding="utf-8")
    assert "train/negation: **worse**, caught -> missed (1 of 3 attempts passed)" in text


def test_a_changed_case_that_recovers_is_not_a_regression(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN], save_baseline=True)
    (results_file,) = eval_dir.eval_results_dir.glob("fidelity.*.jsonl")
    results_file.unlink()  # as with a changed prompt: everything is measured again
    report, client = evaluate("fidelity", [FAITHFUL, FAITHFUL, NOT_SHOWN, NOT_SHOWN])
    assert len(client.calls) == 4  # two cases, then two more attempts at the changed one
    assert results(report)["train/negation"] == "caught"
    text = report_path(eval_dir.evals_dir, report.set, LITE).read_text(encoding="utf-8")
    assert "No case changed." in text


def test_an_unfinished_run_saves_no_baseline(evaluate: Evaluate, eval_dir: Settings) -> None:
    evaluate("fidelity", [FAITHFUL], max_requests=1, save_baseline=True)
    assert not baseline_path(eval_dir.evals_dir, "fidelity", LITE).exists()


def test_a_regression_that_is_not_confirmed_yet_does_not_replace_the_baseline(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN], save_baseline=True)
    edit_prompt(eval_dir, "fidelity_check")
    report, _ = evaluate("fidelity", [FAITHFUL] * 2, max_requests=2, save_baseline=True)
    assert report.worse == ["train/negation"]
    assert report.unfinished and not report.saved_as_baseline
    assert load_baseline(eval_dir.evals_dir, "fidelity", LITE).cases["train/negation"].ok


def test_editing_a_note_or_credit_keeps_the_regression_check(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("simplifier", [EASY, EASY], save_baseline=True)
    source = {**SOURCE, "author": "Someone", "url": "https://example.org", "licence": "CC0"}
    edited = [{**simplifier_case(n), "covers": "x", "source": source} for n in ("one", "two")]
    write_cases(eval_dir, "simplifier", edited)
    edit_prompt(eval_dir, "simplifier")
    report, _ = evaluate("simplifier", [HARD] * 6)
    assert report.worse == ["one", "two"] and report.not_compared is None


def test_changed_grading_is_not_reported_as_a_regression(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    lenient = replace(eval_dir, stretch_words=99, hard_words=99, max_unlisted_share=1.0)
    evaluate("simplifier", [EASY, HARD], save_baseline=True, settings=lenient)
    report, client = evaluate("simplifier", [], settings=replace(lenient, hard_words=0))
    assert client.calls == [] and report.worse == []
    assert "grading settings" in report.not_compared
    text = report_path(eval_dir.evals_dir, report.set, LITE).read_text(encoding="utf-8")
    assert "grading settings" in text and "No case changed." not in text
    old, new = history(eval_dir)
    assert old["grading_hash"] != new["grading_hash"]


def test_grading_hash_changes_with_the_word_list_but_not_with_its_order(
    settings: Settings,
) -> None:
    entries = [("上る", "あがる", "N4"), ("上がる", "あがる", "N4")]
    first = grading_hash(settings, WordList.from_entries(entries))
    assert grading_hash(settings, WordList.from_entries(entries[::-1])) == first
    assert grading_hash(settings, WordList.from_entries(entries[:1])) != first


def test_an_edited_case_is_not_compared_with_the_baseline(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN], save_baseline=True)
    pair = {**FIDELITY_PAIR, "draft": FIDELITY_PAIR["draft"] + "人が集まりました。"}
    write_cases(eval_dir, "fidelity", [pair])
    _, client = evaluate("fidelity", [FAITHFUL, FAITHFUL])
    assert len(client.calls) == 2  # no extra attempts
    text = report_path(eval_dir.evals_dir, "fidelity", LITE).read_text(encoding="utf-8")
    assert "not compared: train/faithful, train/negation" in text


def test_replacing_a_baseline_shows_what_got_worse(evaluate: Evaluate, eval_dir: Settings) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN], save_baseline=True)
    edit_prompt(eval_dir, "fidelity_check")
    report, _ = evaluate("fidelity", [FAITHFUL] * 4, save_baseline=True)
    assert report.worse == ["train/negation"]
    text = report_path(eval_dir.evals_dir, report.set, LITE).read_text(encoding="utf-8")
    assert "compared here with the one it replaced" in text and "caught -> missed" in text
    saved = load_baseline(eval_dir.evals_dir, "fidelity", LITE)
    assert not saved.cases["train/negation"].ok


# --- history ------------------------------------------------------------------------------------


def history(settings: Settings) -> list[dict[str, str]]:
    """Rows of the history file.

    Args:
        settings: Settings.

    Returns:
        The rows, or an empty list if there is no file.
    """
    path = settings.evals_dir / "history.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_history_keeps_every_prompt_also_without_a_new_version(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    evaluate("fidelity", [FAITHFUL, NOT_SHOWN])
    evaluate("fidelity", [])  # only reads the saved results again
    edit_prompt(eval_dir, "fidelity_check")
    evaluate("fidelity", [FAITHFUL, FAITHFUL])

    old, new = history(eval_dir)
    assert (old["passed"], new["passed"], new["cases"]) == ("2", "1", "2")
    assert old["prompt"] == new["prompt"] and old["prompt_hash"] != new["prompt_hash"]
    assert old["cases_hash"] == new["cases_hash"]
    assert new["scores"] == "Errors caught: 0 of 1; False alarms: 0 of 1"


def test_history_leaves_out_unfinished_runs(evaluate: Evaluate, eval_dir: Settings) -> None:
    evaluate("fidelity", [FAITHFUL], max_requests=1)
    assert history(eval_dir) == []


# --- settings and command -----------------------------------------------------------------------


def test_one_model_is_used_for_every_step_and_requests_are_left_for_lessons(
    settings: Settings,
) -> None:
    changed = eval_settings(settings, LITE)
    assert {changed.step(name).spec.model for name in STEPS} == {LITE}
    assert changed.limits[LITE].rpd == settings.limits[LITE].rpd - KEEP_REQUESTS


@pytest.mark.parametrize("model", ["main", "gemini-4-hydrogen"])
def test_a_step_is_measured_with_the_thinking_level_it_has_in_lessons(
    settings: Settings, model: str
) -> None:
    changed = eval_settings(settings, model)
    assert {changed.step(name).spec.name for name in STEPS} == {"main"}
    assert changed.step("simplifier").thinking == "medium"
    assert changed.step("coach").thinking is None  # has another model in lessons


def test_lite_checking_grammar_with_a_model_does_not_make_its_evaluations_free(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(LLM_PROFILE="lite")
    main = settings.models["main"]
    steps = settings.profiles[Profile.LITE] | {"grammar_check": StepModel(main)}
    settings = replace(
        settings,
        profiles={**settings.profiles, Profile.LITE: steps},
        free_limits={main.model: ModelLimits(rpd=1)},
    )
    changed = eval_settings(settings, "main")
    assert changed.profile is Profile.MAIN
    assert changed.limit_for(main.model).rpd == settings.limits[main.model].rpd - KEEP_REQUESTS


def test_a_paid_model_can_be_measured_without_a_main_profile(settings: Settings) -> None:
    lite_only = replace(settings, profiles={Profile.LITE: settings.profiles[Profile.LITE]})
    changed = eval_settings(lite_only, "main")
    assert changed.profile is Profile.MAIN
    assert {changed.step(name).spec.name for name in STEPS} == {"main"}


def test_a_model_that_is_not_configured_is_refused(settings: Settings) -> None:
    with pytest.raises(ConfigError, match="No model 'gemini-9'"):
        eval_settings(settings, "gemini-9")


def test_evaluations_can_have_their_own_prompts(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(DIGEST_EVAL_PROMPTS_DIR="/eval-prompts")
    assert eval_settings(settings, LITE).prompts_dir == Path("/eval-prompts")
    assert settings.prompts_dir == REPO_ROOT / "prompts"  # lessons


@pytest.mark.parametrize(("model", "tokens"), [(LITE, 8192), ("gemini-4-hydrogen", 32768)])
def test_output_limit_follows_the_model(settings: Settings, model: str, tokens: int) -> None:
    assert eval_settings(settings, model).step("simplifier").spec.max_output_tokens == tokens


@pytest.mark.parametrize("profile", ["main", "lite"])
def test_the_lite_model_is_the_default(
    make_settings: Callable[..., Settings], profile: str
) -> None:
    changed = eval_settings(make_settings(LLM_PROFILE=profile), None)
    assert {changed.step(name).spec.model for name in STEPS} == {LITE}


@pytest.mark.parametrize("profile", ["main", "lite"])
@pytest.mark.parametrize(
    ("model", "key", "costs"), [(LITE, "test-free", False), ("main", "test-paid", True)]
)
def test_the_model_decides_the_key_and_the_price(
    make_settings: Callable[..., Settings], profile: str, model: str, key: str, costs: bool
) -> None:
    changed = eval_settings(make_settings(LLM_PROFILE=profile), model)
    assert changed.api_key("gemini") == key
    assert (changed.step("coach").spec.price.usd(1000, 1000) > 0) is costs


@pytest.mark.parametrize(
    ("error", "code"), [(ConfigError("No daily limit"), 2), (Fatal("bad key"), 1)]
)
def test_command_reports_expected_errors(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, error: Exception, code: int
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    monkeypatch.setattr(cli, "run_set", fail)
    result = CliRunner().invoke(cli.app, ["eval", "--set", "fidelity", "--model", LITE])
    assert result.exit_code == code and str(error) in result.stderr


def test_results_on_a_local_model_stay_out_of_git(eval_dir: Settings, evaluate: Evaluate) -> None:
    before = sorted(eval_dir.evals_dir.rglob("*"))
    settings = replace(eval_dir, local_models=frozenset({LITE}))
    evaluate("fidelity", [{"issues": []}] * 10, settings=settings, save_baseline=True)
    assert sorted(eval_dir.evals_dir.rglob("*")) == before
    local = settings.eval_results_dir
    assert report_path(local, "fidelity", LITE).exists()
    assert baseline_path(local, "fidelity", LITE).exists()
    assert (local / "history.csv").exists()


# --- coach set ----------------------------------------------------------------------------------


def coach_case(case_id: str, meaning_ok: bool) -> dict:
    """A case of the coach set, as in the YAML file.

    Args:
        case_id: Case id.
        meaning_ok: The right verdict.

    Returns:
        The case.
    """
    return {
        "id": case_id,
        "covers": "test",
        "text": "駅は静か。電車が走る。",
        "sentence": "電車が走る。",
        "reference": "A train runs.",
        "translation": f"Translation {case_id}.",
        "meaning_ok": meaning_ok,
        "close": meaning_ok,
        "source": {k: v for k, v in SOURCE.items() if k != "text"},
    }


def test_coach_answers_are_scored_by_what_the_case_expects(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    def verdict(ok: bool, is_translation: bool = True, close: bool | None = None) -> dict:
        comment = {"sentence": 2, "is_translation": is_translation, "comment": "Because."}
        return {
            "feedback": [{**comment, "meaning_ok": ok, "close": ok if close is None else close}]
        }

    expected = {"a": True, "b": False, "c": True, "d": False}
    tasks = [{**coach_case(i, False), "other_task": True} for i in ("e", "f")]
    loose = [{**coach_case(i, True), "close": False} for i in ("g", "h")]
    cases = [coach_case(i, ok) for i, ok in expected.items()] + loose + tasks
    write_cases(eval_dir, "coach", cases)
    answers = [verdict(ok) for ok in (True, False, False, True)]
    answers += [verdict(True, close=False), verdict(True)]
    report, client = evaluate("coach", [*answers, verdict(False, False), verdict(False)])

    assert results(report) == {
        "a": "accepted",
        "b": "flagged",
        "c": "false alarm",
        "d": "missed",
        "g": "marked loose",
        "h": "called close",
        "e": "refused",
        "f": "answered",
    }
    assert report.summary == {
        "Close translations accepted": "1 of 2",
        "Loose translations marked": "1 of 2",
        "Meaning errors flagged": "1 of 2",
        "Other tasks refused": "1 of 2",
    }
    prompt = client.calls[0][2]
    assert "1. 駅は静か。" in prompt and "sentence: 2\nreference: A train runs." in prompt
    again, client = evaluate("coach", [])
    assert client.calls == [] and results(again) == results(report)


def test_an_answer_that_the_guardrail_throws_away_is_a_failed_case(
    evaluate: Evaluate, eval_dir: Settings
) -> None:
    def answer(comment: str) -> dict:
        checked = {"is_translation": True, "meaning_ok": True, "close": True}
        return {"feedback": [{"sentence": 2, "comment": comment, **checked}]}

    write_cases(eval_dir, "coach", [coach_case("a", True), coach_case("b", True)])
    report, _ = evaluate("coach", [answer("See https://example.com"), answer("Good.")])
    assert results(report) == {"a": "invalid output", "b": "accepted"}
    assert report.unfinished is None
    _, client = evaluate("coach", [])
    assert client.calls == []  # saved, so it is not sent again


# --- the cases in Git ---------------------------------------------------------------------------


def test_simplifier_cases_in_git_are_valid() -> None:
    assert load_simplifier_cases(REPO_ROOT / "evals" / "cases" / "simplifier.yaml")


def test_no_article_is_in_two_sets() -> None:
    # Otherwise a prompt tuned on one set is measured on the same texts in another.
    # Coach is left out until its cases have articles of their own (docs/features).
    cases = REPO_ROOT / "evals" / "cases"
    sets = {
        "simplifier": load_simplifier_cases(cases / "simplifier.yaml"),
        "simplifier_scp": load_simplifier_cases(cases / "simplifier_scp.yaml"),
        "fidelity": load_fidelity_cases(cases / "fidelity.yaml"),
    }
    used_in: dict[str, set[str]] = {}
    for name, loaded in sets.items():
        for case in loaded:
            used_in.setdefault(unquote(case.source.url), set()).add(name)
    assert {url: names for url, names in used_in.items() if len(names) > 1} == {}


def test_fidelity_cases_in_git_all_pass_the_code_guardrail() -> None:
    # An error the guardrail already catches would not test the model (D24).
    cases = load_fidelity_cases(REPO_ROOT / "evals" / "cases" / "fidelity.yaml")
    for case in cases:
        report = check_facts(
            case.draft,
            draft_number=1,
            source=case.source.text,
            title=case.source.title,
            published_on=case.source.published_on,
        )
        assert report.passed, (case.id, report.problems)


def test_the_guardrail_lets_every_coach_case_through() -> None:
    for case in load_coach_cases(REPO_ROOT / "evals" / "cases" / "coach.yaml"):
        check_input(case.translation, case.id, meaning=case.reference)


def test_evaluations_do_not_read_what_the_learner_knows(
    evaluate: Evaluate, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute(
        "INSERT INTO known_grammar (pattern, lesson_id, known_at) VALUES ('〜ため', 'old', '')"
    )
    conn.execute(
        "INSERT INTO known_words (word, reading, lesson_id, known_at) "
        "VALUES ('報道', 'ほうどう', 'old', '')"
    )
    built = []

    def record(**kwargs: Any) -> Deps:
        built.append(Deps(**kwargs))
        return built[-1]

    monkeypatch.setattr("digest.evals.run.Deps", record)
    evaluate("simplifier", [EASY, EASY])
    assert [(d.known_grammar, d.known_words) for d in built] == [([], NONE_KNOWN)]
