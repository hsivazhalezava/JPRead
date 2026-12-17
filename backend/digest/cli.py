"""Command line: digest import | run | budget | show | wordlist."""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated, NoReturn

import httpx
import typer

from digest import db
from digest.config import ConfigError, Settings, load_settings
from digest.grading.common import WordDataMissing
from digest.grading.levels import LENGTH_BANDS
from digest.llm.budget import Budget
from digest.runner import ResumeError, RunLocked, run_lesson, run_lock

app = typer.Typer(no_args_is_help=True, add_completion=False)
import_app = typer.Typer(no_args_is_help=True, help="Import source archives.")
wordlist_app = typer.Typer(no_args_is_help=True, help="Word data.")
app.add_typer(import_app, name="import")
app.add_typer(wordlist_app, name="wordlist")


def _fail(message: str, code: int) -> NoReturn:
    typer.secho(message, fg="red", err=True)
    raise typer.Exit(code)


def _settings() -> Settings:
    try:
        return load_settings()
    except ConfigError as e:
        _fail(f"Configuration error: {e}", 2)


@import_app.command("wikinews")
def import_wikinews(
    dump_date: Annotated[str | None, typer.Option(help="Pinned dump date, e.g. 20261201")] = None,
) -> None:
    """Download the pinned Japanese Wikinews dump once and import it.
    \f

    Args:
        dump_date: Pinned dump date. Defaults to the one in config.yaml.

    Raises:
        typer.Exit: Code 2 on a bad date or configuration, 1 if the download fails.
    """
    from digest.sources import wikinews

    settings = _settings()
    dump_date = dump_date or settings.wikinews_dump_date
    if dump_date not in wikinews.DUMPS:
        _fail(f"No pinned Wikinews dump for {dump_date}. Known: {sorted(wikinews.DUMPS)}", 2)
    try:
        path = wikinews.ensure_dump(settings.downloads_dir, dump_date, settings.user_agent)
    except (httpx.HTTPError, ValueError) as e:  # ValueError: checksum mismatch
        _fail(f"Download failed: {e}", 1)
    typer.echo(f"Dump: {path} (SHA-1 verified)")
    conn = db.connect(settings.db_path)
    report = wikinews.import_dump(conn, path)
    typer.echo(f"Pages read: {report.pages_seen}")
    typer.echo(
        f"Articles: {report.imported} new, {report.updated} updated, {report.unchanged} unchanged"
    )
    typer.echo("Skipped:")
    for reason, n in report.skipped.most_common():
        typer.echo(f"  {reason:28} {n}")
    counts = db.catalog_counts(conn, wikinews.SOURCE)
    typer.echo(f"Catalog: {counts}")


@wordlist_app.command("fetch")
def wordlist_fetch(
    refresh: Annotated[bool, typer.Option(help="Download JMdict again")] = False,
) -> None:
    """Download JMdict (not committed; see docs/decisions.md D13).
    \f

    Args:
        refresh: Download JMdict again even if it is already there.

    Raises:
        typer.Exit: Code 2 if the configuration is invalid, 1 if the download fails.
    """
    from digest.grading import common

    settings = _settings()
    try:
        path = common.fetch_jmdict(settings.downloads_dir, settings.user_agent, refresh=refresh)
    except httpx.HTTPError as e:
        _fail(f"Download failed: {e}", 1)
    typer.echo(path)
    typer.echo(common.CREDIT)


@app.command()
def run(
    source: Annotated[str, typer.Option(help="Source to use")] = "wikinews",
    level: Annotated[str | None, typer.Option(help="Target JLPT level")] = None,
    lesson_date: Annotated[
        str | None, typer.Option("--date", help="Lesson date, YYYY-MM-DD (default today)")
    ] = None,
    resume: Annotated[str | None, typer.Option(help="Resume an unfinished run id")] = None,
) -> None:
    """Generate today's adapted text: curator, simplifier and grader.
    \f

    Args:
        source: Source to use. Only "wikinews" for now.
        level: Target JLPT level. Defaults to the one in config.yaml.
        lesson_date: ISO date of the lesson. Defaults to today.
        resume: Id of a paused, failed or interrupted run to continue.

    Raises:
        typer.Exit: Code 2 on bad arguments, configuration or missing word data, 1 if the
            run is locked or failed, 3 if it paused on quota.
    """
    settings = _settings()
    if source != "wikinews":
        _fail("Only --source wikinews is available in M1.", 2)
    level = level or settings.default_level
    if level not in LENGTH_BANDS:
        _fail(
            f"Level {level} is not supported. Use one of {', '.join(LENGTH_BANDS)} "
            "(--level, or default_level in config.yaml).",
            2,
        )
    try:
        day = date.fromisoformat(lesson_date) if lesson_date else date.today()
    except ValueError:
        _fail(f"--date must be a date like 2026-12-17, not {lesson_date!r}.", 2)
    try:
        settings.require_llm()
    except ConfigError as e:
        _fail(f"Configuration error: {e}", 2)

    main_t, lite_t = settings.target("main"), settings.target("lite")
    typer.secho(
        f"Mode {settings.mode}: main={main_t.provider}/{main_t.model}, "
        f"lite={lite_t.provider}/{lite_t.model}. Tracing: "
        f"{'Langfuse' if settings.langfuse_enabled else 'off (no Langfuse keys)'}",
        fg="cyan",
    )
    conn = db.connect(settings.db_path)
    try:
        with run_lock(settings.data_dir / "run.lock"):
            outcome = run_lesson(
                settings,
                conn,
                source=source,
                lesson_date=day,
                target_level=level,
                resume_run_id=resume,
                progress=typer.echo,
            )
    except RunLocked as e:
        _fail(str(e), 1)
    except (ResumeError, WordDataMissing) as e:
        _fail(str(e), 2)

    if outcome.status == "paused_quota" and outcome.paused:
        resets = outcome.paused.resets_at.astimezone()
        typer.secho(f"\nPaused: {outcome.paused}", fg="yellow")
        typer.secho(
            f"Resets {resets:%Y-%m-%d %H:%M %Z}. Resume with: digest run --resume {outcome.run_id}",
            fg="yellow",
        )
        raise typer.Exit(3)

    if outcome.status == "failed":
        typer.secho(f"\nRun {outcome.run_id} failed: {outcome.error}", fg="red")
        typer.secho(
            f"Finished steps are checkpointed. Retry with: digest run --resume {outcome.run_id}",
            fg="red",
        )
        raise typer.Exit(1)

    result = outcome.result
    typer.echo("")
    typer.secho(f"Run {outcome.run_id}: {outcome.status}", fg="green", bold=True)
    if result:
        label = "  [harder than requested]" if result.harder_than_requested else ""
        if result.length_off_target:
            label += "  [length off target]"
        dev = "  [dev]" if result.generated_in_dev_mode else ""
        typer.secho(f"{result.title}  ({result.published_on}){label}{dev}", bold=True)
        typer.echo(
            f"Target {result.target_level}, about {result.estimated_level}; "
            f"drafts used {result.drafts_used}; length {result.length_ratio:.0%}; "
            f"part {result.part}/{result.parts_total}"
        )
        typer.echo("")
        typer.echo(result.text)
        typer.echo("")
        typer.echo(result.attribution)
    if outcome.trace_url:
        typer.echo(f"Trace: {outcome.trace_url}")


@app.command()
def budget() -> None:
    """Today's LLM requests per model against the configured limits.
    \f

    Raises:
        typer.Exit: If the configuration is invalid.
    """
    settings = _settings()
    conn = db.connect(settings.db_path)
    b = Budget(conn, settings)
    typer.echo(f"Mode {settings.mode}")
    for role in ("main", "lite"):
        t = settings.target(role)
        typer.echo(f"  {role}: {t.provider}/{t.model}")
    for model, limits in settings.limits.items():
        u = b.usage(model)
        rpm = f", {limits.rpm}/min" if limits.rpm else ""
        typer.echo(f"{model:24} {u.used:4}/{u.limit} today{rpm}, {u.remaining} left")
    resets = b.usage(next(iter(settings.limits))).resets_at.astimezone()
    typer.echo(f"Daily counters reset at {resets:%Y-%m-%d %H:%M %Z} (midnight Pacific).")


@app.command()
def show(run_id: str, drafts: bool = typer.Option(False, help="Show every draft")) -> None:
    """Show a run: status, result and, with --drafts, each draft with the grader's reasons.
    \f

    Args:
        run_id: Id of the run.
        drafts: Show every draft from the checkpoint instead of the result.

    Raises:
        typer.Exit: If the configuration is invalid or there is no such run.
    """
    settings = _settings()
    conn = db.connect(settings.db_path)
    row = db.get_run(conn, run_id)
    if row is None:
        _fail(f"No run {run_id}", 1)
    typer.echo(
        f"Run {row['id']}: {row['status']} | {row['source']} {row['target_level']} | "
        f"mode {row['mode']} | started {row['started_at']}"
    )
    if row["error"]:
        typer.echo(f"Error: {row['error']}")
    if row["trace_url"]:
        typer.echo(f"Trace: {row['trace_url']}")
    calls = conn.execute(
        "SELECT node, purpose, model, outcome FROM llm_calls WHERE run_id = ? ORDER BY id",
        (run_id,),
    ).fetchall()
    typer.echo("LLM calls:")
    for c in calls:
        typer.echo(f"  {c['node']:14} {c['purpose']:7} {c['model']:24} {c['outcome']}")
    if drafts:
        _show_drafts(settings, run_id)
    elif row["result"]:
        typer.echo(json.dumps(json.loads(row["result"]), ensure_ascii=False, indent=2))


def _show_drafts(settings: Settings, run_id: str) -> None:
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver

    from digest.grading.rules import GradeReport

    with sqlite3.connect(settings.checkpoint_path) as cconn:
        saver = SqliteSaver(cconn)
        checkpoint = saver.get({"configurable": {"thread_id": run_id}})
    if checkpoint is None:
        typer.echo("No checkpoint for this run.")
        return
    values = checkpoint["channel_values"]
    for d, r in zip(values.get("drafts", []), values.get("grade_reports", []), strict=False):
        report = GradeReport.model_validate(r)
        typer.secho(
            f"\n--- Draft {d['index']} ({report.verdict}, length {d['length_ratio']:.0%})",
            bold=True,
        )
        typer.echo(d["text"])
        for p in report.problems:
            typer.echo(f"  - {p}")
        for w in report.warnings:
            typer.echo(f"  ? {w}")


@app.callback()
def main() -> None:
    """Japanese Daily Digest."""


if __name__ == "__main__":
    app()
