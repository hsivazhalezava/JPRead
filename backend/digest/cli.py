"""Command line: digest import | run | speech | budget | show | wordlist."""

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
from digest.graph.nodes.speech import add_audio
from digest.llm.budget import Budget
from digest.models import Lesson, RubySpan
from digest.runner import ResumeError, RunLocked, build_speech, run_lesson, run_lock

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
    """Generate today's lesson: adapted text, translation, glossary and audio.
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
        _fail("Only --source wikinews is available for now.", 2)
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
        if outcome.resumable:
            typer.secho(
                "Finished steps are checkpointed. "
                f"Retry with: digest run --resume {outcome.run_id}",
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
        _print_lesson(result)
    if outcome.trace_url:
        typer.echo(f"Trace: {outcome.trace_url}")


def _print_lesson(lesson: Lesson) -> None:
    for s in lesson.sentences:
        typer.echo(
            f"{s.index:3} " + "".join(_plain_ruby(r) for t in s.tokens for r in t.ruby)
            if s.tokens
            else f"{s.index:3} {s.ja}"
        )
        if s.en:
            typer.echo(f"    {s.en}")
    if lesson.glossary:
        typer.secho("\nGlossary", bold=True)
        for g in lesson.glossary:
            meaning = g.meaning or "(no meaning found)"
            typer.echo(f"  {g.word} ({g.reading}) {g.level or '-'}: {meaning}")
    if lesson.grammar_notes:
        typer.secho("\nGrammar", bold=True)
        for n in lesson.grammar_notes:
            typer.echo(f"  {n.pattern} (sentence {n.sentence}): {n.explanation}")
    typer.echo("")
    with_audio = sum(s.audio_path is not None for s in lesson.sentences)
    if with_audio:
        typer.echo(
            f"Audio: {with_audio} of {len(lesson.sentences)} sentences. {lesson.voice_credit}"
        )
    if with_audio < len(lesson.sentences):
        typer.echo(f"Generate missing audio with: digest speech {lesson.id}")
    for line in (lesson.attribution, lesson.dictionary_credit):
        if line:
            typer.echo(line)


def _plain_ruby(span: RubySpan) -> str:
    return f"{span.text}({span.reading})" if span.reading else span.text


@app.command()
def speech(lesson_id: str) -> None:
    """Generate missing audio for a saved lesson, or redo it after changing data/readings.yaml.
    \f

    Args:
        lesson_id: Lesson id, which is the id of its run.

    Raises:
        typer.Exit: Code 1 if there is no such lesson or some audio could not be made, 2 if the
            configuration is invalid.
    """
    settings = _settings()
    conn = db.connect(settings.db_path)
    lesson = db.get_lesson(conn, lesson_id)
    if lesson is None:
        _fail(f"No lesson {lesson_id}", 1)
    with build_speech(settings) as engine:
        sentences, credit = add_audio(lesson.sentences, engine, settings.data_dir, typer.echo)
    db.save_lesson(
        conn,
        lesson.model_copy(
            update={"sentences": sentences, "voice_credit": credit or lesson.voice_credit}
        ),
    )
    if any(s.audio_path is None for s in sentences):
        raise typer.Exit(1)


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
    elif lesson := db.get_lesson(conn, run_id):
        _print_lesson(lesson)
    elif row["result"]:  # runs from before lessons had their own table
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
    facts = {r["draft"]: r for r in values.get("fact_reports", [])}
    fidelity = {r["draft"]: r for r in values.get("fidelity_reports", [])}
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
        for name, reports in (("guardrail", facts), ("fidelity", fidelity)):
            if f := reports.get(d["index"]):
                typer.echo(f"  {name} {'passed' if f['passed'] else 'failed'}")
                for p in f["problems"]:
                    typer.echo(f"  - {p}")


@app.callback()
def main() -> None:
    """Japanese Daily Digest."""


if __name__ == "__main__":
    app()
