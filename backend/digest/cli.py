"""Command line: digest import | run | serve | speech | sync | forms | budget | show | eval |
wordlist."""

from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Annotated, NoReturn

import httpx
import typer

from digest import db, db_articles, db_lessons
from digest.config import STEPS, ConfigError, Profile, Settings, load_settings
from digest.evals.report import report_path
from digest.evals.run import KEEP_REQUESTS, eval_settings, run_set
from digest.evals.sets import SetName
from digest.grading.forms import WordForms, word_forms
from digest.grading.jmdict import WordDataMissing
from digest.grading.levels import LENGTH_BANDS
from digest.grading.tokeniser import Token, tokenize
from digest.grading.wordlist import WordList
from digest.graph.history import draft_records
from digest.graph.nodes.speech import regenerate_audio
from digest.llm.budget import Budget
from digest.llm.errors import Fatal, LimitReached
from digest.models import DEFAULT_SOURCE, Book, Lesson, RubySpan, RunSource, RunStatus
from digest.runner import (
    RemakeError,
    ResumeError,
    RunLocked,
    RunOutcome,
    build_speech,
    checkpoint_values,
    lesson_to_remake,
    needs_llm,
    run_lesson,
    run_lock,
    settings_of_run,
)
from digest.sources.archive import ImportReport
from digest.sync import sync_lessons

SHUTDOWN_SECONDS = 2  # how long the server waits for open requests when it stops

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
    with closing(db.connect(settings.db_path)) as conn:
        report = wikinews.import_dump(conn, path)
        _report_import(report, db_articles.catalog_counts(conn, wikinews.SOURCE))


@import_app.command("scp")
def import_scp() -> None:
    """Download the pinned SCP-JP dataset once and import its original Japanese works.
    \f

    Raises:
        typer.Exit: Code 2 on a configuration error, 1 if the download fails.
    """
    from digest.sources import scp_jp

    settings = _settings()
    try:
        path = scp_jp.ensure_dataset(settings.downloads_dir, settings.user_agent)
    except (httpx.HTTPError, ValueError) as e:  # ValueError: checksum mismatch
        _fail(f"Download failed: {e}", 1)
    typer.echo(f"Dataset: {path} (SHA-256 verified)")
    with closing(db.connect(settings.db_path)) as conn:
        _report_import(
            scp_jp.import_dataset(conn, path), db_articles.catalog_counts(conn, scp_jp.SOURCE)
        )


def _report_import(report: ImportReport, counts: dict[str, int]) -> None:
    typer.echo(f"Pages read: {report.pages_seen}")
    typer.echo(
        f"Articles: {report.imported} new, {report.updated} updated, {report.unchanged} unchanged"
    )
    typer.echo("Skipped:")
    for reason, n in report.skipped.most_common():
        typer.echo(f"  {reason:28} {n}")
    typer.echo(f"Catalog: {counts}")


@wordlist_app.command("fetch")
def wordlist_fetch(
    refresh: Annotated[bool, typer.Option(help="Download JMdict again")] = False,
) -> None:
    """Download JMdict (not committed; see docs/areas/level.md D13).
    \f

    Args:
        refresh: Download JMdict again even if it is already there.

    Raises:
        typer.Exit: Code 2 if the configuration is invalid, 1 if the download fails.
    """
    from digest.grading import jmdict

    settings = _settings()
    try:
        path = jmdict.fetch_jmdict(settings.downloads_dir, settings.user_agent, refresh=refresh)
    except httpx.HTTPError as e:
        _fail(f"Download failed: {e}", 1)
    typer.echo(path)
    typer.echo(jmdict.CREDIT)


def _check_models(settings: Settings) -> None:
    """Stop on a wrong model setting, and show which models will be used."""
    try:
        settings.require_llm()
    except ConfigError as e:
        _fail(f"Configuration error: {e}", 2)

    models = ", ".join(dict.fromkeys(settings.run_models().values()))
    typer.secho(
        f"Profile {settings.profile}: {models}. Tracing: "
        f"{'Langfuse' if settings.langfuse_enabled else 'off (no Langfuse keys)'}",
        fg="cyan",
    )


@app.command()
def run(
    source: Annotated[RunSource, typer.Option(help="Where the lesson comes from")] = DEFAULT_SOURCE,
    level: Annotated[str | None, typer.Option(help="Target JLPT level")] = None,
    lesson_date: Annotated[
        str | None, typer.Option("--date", help="Lesson date, YYYY-MM-DD (default today)")
    ] = None,
    resume: Annotated[str | None, typer.Option(help="Resume an unfinished run id")] = None,
    remake: Annotated[
        str | None, typer.Option(help="Make a saved lesson again, by its lesson id")
    ] = None,
    profile: Annotated[
        Profile | None, typer.Option(help="Profile of a remake (default: the one in use)")
    ] = None,
) -> None:
    """Generate today's lesson: adapted text, translation, glossary and audio, or a Tadoku book.
    \f

    Args:
        source: Where the lesson comes from. A resumed run and a remake keep their own.
        level: Target JLPT level. Defaults to the one set in the app, then config.yaml. For a
            remake, to the target of the lesson.
        lesson_date: ISO date of the lesson. Defaults to today.
        resume: Id of a paused, failed or interrupted run to continue.
        remake: Id of a lesson to make again from the same source text.
        profile: Profile that a remake uses. Defaults to the one in use.

    Raises:
        typer.Exit: Code 2 on bad arguments, configuration or missing word data, 1 if the
            run is locked or failed, 3 if it paused at a limit.
    """
    settings = _settings()
    if remake and resume:
        _fail("Use either --remake or --resume.", 2)
    if profile:
        if not remake:
            _fail("--profile is only for --remake. Other runs use the one in config.yaml.", 2)
        try:
            settings = settings.with_profile(profile)
        except ConfigError as e:
            _fail(f"Configuration error: {e}", 2)
    with closing(db.connect(settings.db_path)) as conn:
        if resume and (row := db.get_run(conn, resume)):
            source = row["source"]
            settings = settings_of_run(settings, conn, row) or settings
        if remake:
            try:
                lesson = lesson_to_remake(conn, remake)
            except RemakeError as e:
                _fail(str(e), 2)
            level = level or lesson.target_level
            source = db_lessons.lesson_source(conn, remake)
        level = level or db.target_level(conn, settings.default_level)
        if level not in LENGTH_BANDS:
            _fail(
                f"Level {level} is not supported. Use one of {', '.join(LENGTH_BANDS)} "
                "(--level, the level in the app's settings, or default_level in config.yaml).",
                2,
            )
        day = _parse_day(lesson_date)
        if needs_llm(source):
            _check_models(settings)
        try:
            with run_lock(settings.data_dir / "run.lock"):
                outcome = run_lesson(
                    settings,
                    conn,
                    source=source,
                    lesson_date=day,
                    target_level=level,
                    resume_run_id=resume,
                    remake_lesson_id=remake,
                    progress=typer.echo,
                )
        except RunLocked as e:
            _fail(str(e), 1)
        except (ResumeError, RemakeError, WordDataMissing) as e:
            _fail(str(e), 2)

    if outcome.paused:
        _report_pause(outcome.run_id, outcome.paused)
        raise typer.Exit(3)
    if outcome.status == RunStatus.FAILED:
        _report_failure(outcome)
        raise typer.Exit(1)
    _report_success(outcome, settings.data_dir)


def _parse_day(lesson_date: str | None) -> date:
    try:
        return date.fromisoformat(lesson_date) if lesson_date else date.today()
    except ValueError:
        _fail(f"--date must be a date like 2026-12-17, not {lesson_date!r}.", 2)


def _report_pause(run_id: str, paused: LimitReached) -> None:
    resets = paused.resets_at.astimezone()
    typer.secho(f"\nPaused: {paused}", fg="yellow")
    typer.secho(
        f"Resets {resets:%Y-%m-%d %H:%M %Z}. Resume with: digest run --resume {run_id}",
        fg="yellow",
    )


def _report_failure(outcome: RunOutcome) -> None:
    typer.secho(f"\nRun {outcome.run_id} failed: {outcome.error}", fg="red")
    if outcome.resumable:
        typer.secho(
            f"Finished steps are checkpointed. Retry with: digest run --resume {outcome.run_id}",
            fg="red",
        )


def _report_success(outcome: RunOutcome, data_dir: Path) -> None:
    lesson = outcome.result
    typer.echo("")
    typer.secho(f"Run {outcome.run_id}: {outcome.status}", fg="green", bold=True)
    if lesson and lesson.book:
        _print_book(lesson, lesson.book, data_dir)
    elif lesson:
        _print_summary(lesson)
        typer.echo("")
        _print_lesson(lesson)
    if outcome.trace_url:
        typer.echo(f"Trace: {outcome.trace_url}")


def _print_book(lesson: Lesson, book: Book, data_dir: Path) -> None:
    typer.secho(f"{lesson.title}  (Tadoku level {book.level})", bold=True)
    for path in filter(None, (book.pdf_path, book.audio_path)):
        typer.echo(data_dir / path)
    typer.echo(lesson.attribution)


def _print_summary(lesson: Lesson) -> None:
    flags = {
        "harder than requested": lesson.harder_than_requested,
        "length off target": lesson.length_off_target,
        "lite": lesson.generated_in_dev_mode,
    }
    labels = "".join(f"  [{name}]" for name, is_set in flags.items() if is_set)
    typer.secho(f"{lesson.title}  ({lesson.published_on}){labels}", bold=True)
    typer.echo(
        f"Target {lesson.target_level}, about {lesson.estimated_level}; "
        f"drafts used {lesson.drafts_used}; length {lesson.length_ratio:.0%}; "
        f"part {lesson.part}/{lesson.parts_total}"
    )


def _print_lesson(lesson: Lesson) -> None:
    for s in lesson.sentences:
        # An unmodified text has no tokens.
        text = "".join(_plain_ruby(r) for t in s.tokens for r in t.ruby) if s.tokens else s.ja
        typer.echo(f"{s.index:3} {text}")
        if s.en:
            typer.echo(f"    {s.en}")
    _print_notes(lesson)
    typer.echo("")
    _print_audio(lesson)
    for line in filter(None, (lesson.attribution, lesson.dictionary_credit)):
        typer.echo(line)


def _print_notes(lesson: Lesson) -> None:
    if lesson.glossary:
        typer.secho("\nGlossary", bold=True)
        for g in lesson.glossary:
            meaning = g.meaning or "(no meaning found)"
            typer.echo(f"  {g.word} ({g.reading}) {g.level or '-'}: {meaning}")
    if lesson.grammar_notes:
        typer.secho("\nGrammar", bold=True)
        for n in lesson.grammar_notes:
            typer.echo(f"  {n.pattern} {n.level or '-'} (sentence {n.sentence}): {n.explanation}")
            for e in n.examples:
                typer.echo(f"    {''.join(_plain_ruby(r) for t in e.tokens for r in t.ruby)}")
                typer.echo(f"    {e.en}")


def _print_audio(lesson: Lesson) -> None:
    total = len(lesson.sentences)
    with_audio = sum(s.audio_path is not None for s in lesson.sentences)
    if with_audio:
        typer.echo(f"Audio: {with_audio} of {total} sentences. {lesson.voice_credit}")
    if with_audio < total:
        typer.echo(f"Generate missing audio with: digest speech {lesson.id}")


def _plain_ruby(span: RubySpan) -> str:
    return f"{span.text}({span.reading})" if span.reading else span.text


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Address to listen on")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port")] = 8000,
    reload: Annotated[bool, typer.Option(help="Restart when the code changes")] = False,
) -> None:
    """Run the API server. With app.schedule on, it also creates today's lesson (config.yaml).
    \f

    Args:
        host: Address to listen on. Keep 127.0.0.1 outside a container.
        port: Port.
        reload: Restart when the code changes, for development.
    """
    import logging

    import uvicorn

    _settings()  # fail early on a broken config.yaml
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    uvicorn.run(
        "digest.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
        # An open progress stream lasts as long as its run, and the server would wait for it.
        timeout_graceful_shutdown=SHUTDOWN_SECONDS,
    )


@app.command()
def speech(lesson_id: str) -> None:
    """Generate missing audio for a saved lesson, or redo it after changing data/readings.yaml.
    \f

    Args:
        lesson_id: Lesson id, which is the id of its run.

    Raises:
        typer.Exit: Code 1 if there is no such lesson or some audio could not be made, which
            leaves the lesson as it was, 2 if the configuration is invalid.
    """
    settings = _settings()
    with closing(db.connect(settings.db_path)) as conn:
        lesson = db_lessons.get_lesson(conn, lesson_id)
        if lesson is None:
            _fail(f"No lesson {lesson_id}", 1)
        speaker = db.voice_speaker(conn, settings.voicevox_speaker)
        with build_speech(settings, speaker) as engine:
            updated = regenerate_audio(conn, lesson, engine, settings.data_dir, typer.echo)
        if updated is None:
            _fail("Audio not made. The lesson is unchanged.", 1)


def _changes_text(changes: Counter[str]) -> str:
    return ", ".join(f"{name} {n}" for name, n in changes.most_common()) or "no changes"


@app.command()
def sync(
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Only say what would change")] = False,
) -> None:
    """Update the words of saved lessons after a change to the code or word list, without an LLM.
    \f

    Args:
        dry_run: Save nothing.

    Raises:
        typer.Exit: Code 1 if a lesson could not be updated, 2 if the configuration is invalid or
            word data is missing.
    """
    settings = _settings()
    try:
        words = WordList.load(settings)
    except WordDataMissing as e:
        _fail(str(e), 2)
    total: Counter[str] = Counter()
    changed = failed = 0
    with closing(db.connect(settings.db_path)) as conn:
        for result in sync_lessons(conn, words, dry_run=dry_run):
            if result.error:
                failed += 1
                typer.secho(f"{result.lesson_id}: failed, {result.error}", fg="red", err=True)
                continue
            typer.echo(f"{result.lesson_id}: {_changes_text(result.changes)}")
            changed += bool(result.changes)
            total += result.changes
    typer.echo(f"Total: {_changes_text(total)}")
    typer.echo(f"Lessons {'that would change' if dry_run else 'updated'}: {changed}")
    if failed:
        _fail(f"Lessons that failed and are unchanged: {failed}", 1)


def _print_forms(sentence: str, tokens: list[Token], words: list[WordForms]) -> None:
    typer.echo(sentence)
    for word in words:
        written = "".join(t.surface for t in tokens[word.start : word.end])
        names = ", ".join(form or "?" for form in word.forms) or "dictionary form"  # である
        typer.echo(f"  {written} ({word.dictionary_form}): {names}")


@app.command()
def forms(
    sentence: Annotated[
        str | None, typer.Argument(help="Japanese text. Without it, the saved lessons")
    ] = None,
) -> None:
    """Name the word forms of a sentence, or of the saved lessons, to check the rules. "?" is an
    ending without a name yet.
    \f

    Args:
        sentence: Text to look at instead of the saved lessons.

    Raises:
        typer.Exit: If the configuration is invalid.
    """
    if sentence is not None:
        tokens = tokenize(sentence)
        _print_forms(sentence, tokens, word_forms(tokens))
        return
    settings = _settings()
    names: Counter[str] = Counter()
    complete = total = 0
    with closing(db.connect(settings.db_path)) as conn:
        for lesson_id in db_lessons.lesson_ids(conn):
            lesson = db_lessons.get_lesson(conn, lesson_id)
            if lesson is None or not lesson.sentences:
                continue
            typer.secho(f"\n{lesson.title} ({lesson_id})", bold=True)
            for s in lesson.sentences:
                tokens = tokenize(s.ja)
                words = word_forms(tokens)
                if words:
                    _print_forms(s.ja, tokens, words)
                total += len(words)
                complete += sum(w.is_complete for w in words)
                names.update(form or "?" for w in words for form in w.forms)
    typer.echo(f"\nWords with every ending named: {complete} of {total}")
    typer.echo(", ".join(f"{name} {n}" for name, n in names.most_common()))


@app.command()
def budget() -> None:
    """This month's cost and today's LLM requests per model, against the limits.
    \f

    Raises:
        typer.Exit: If the configuration is invalid.
    """
    settings = _settings()
    with closing(db.connect(settings.db_path)) as conn:
        b = Budget(conn, settings)
        typer.echo(f"Profile {settings.profile}")
        for name in STEPS:
            step = settings.step(name)
            thinking = f", thinking {step.thinking}" if step.thinking else ""
            fallback = f", else {step.fallback.model}" if step.fallback else ""
            typer.echo(f"  {name:14} {step.spec.provider}/{step.spec.model}{thinking}{fallback}")
        month = b.spending()
        typer.echo(
            f"{month.spent:.2f} of {month.limit:.2f} EUR this month, "
            f"until {month.resets_at.astimezone():%Y-%m-%d %H:%M %Z}"
        )
        for model in settings.limits:
            limits = settings.limit_for(model)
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
    with closing(db.connect(settings.db_path)) as conn:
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
        typer.echo("LLM calls:")
        for c in db.llm_calls_for_run(conn, run_id):
            typer.echo(f"  {c['node']:14} {c['purpose']:7} {c['model']:24} {c['outcome']}")
        if drafts:
            _show_drafts(settings, run_id)
        elif lesson := db_lessons.get_lesson(conn, run_id):
            _print_lesson(lesson)


def _show_drafts(settings: Settings, run_id: str) -> None:
    values = checkpoint_values(settings, run_id)
    if values is None:
        typer.echo("No checkpoint for this run.")
        return
    for d in draft_records(values):
        typer.secho(
            f"\n--- Draft {d.index} ({d.verdict or 'no grade'}, length {d.length_ratio:.0%})",
            bold=True,
        )
        typer.echo(d.text)
        if d.grade:
            for p in d.grade.problems:
                typer.echo(f"  - {p}")
            for w in d.grade.warnings:
                typer.echo(f"  ? {w}")
        for name, report in (("guardrail", d.facts), ("fidelity", d.fidelity)):
            if report:
                typer.echo(f"  {name} {'passed' if report.passed else 'failed'}")
                for p in report.problems:
                    typer.echo(f"  - {p}")


@app.command("eval")
def evaluate(
    name: Annotated[SetName, typer.Option("--set", help="Evaluation set")],
    model: Annotated[str | None, typer.Option(help="Model (default: lite)")] = None,
    repeats: Annotated[int, typer.Option(min=1, help="Attempts at every case")] = 1,
    max_requests: Annotated[
        int | None, typer.Option(min=1, help="Stop after this many LLM requests")
    ] = None,
    save_baseline: Annotated[
        bool, typer.Option(help="Save the result for later runs to be compared with")
    ] = False,
) -> None:
    """Measure the prompts on a set of cases. Uses LLM requests; finished cases are not repeated.
    \f

    Args:
        name: Set to run.
        model: Model for every call.
        repeats: Attempts at every case.
        max_requests: Requests to use at most. KEEP_REQUESTS a day always stay unused.
        save_baseline: Save the result as the baseline.

    Raises:
        typer.Exit: Code 2 on a bad configuration or missing word data, 1 if the provider
            refuses the request, 3 if attempts are missing.
    """
    settings = _settings()
    with closing(db.connect(settings.db_path)) as conn:
        try:
            settings = eval_settings(settings, model)
            report = run_set(
                settings,
                conn,
                name,
                repeats=repeats,
                max_requests=max_requests,
                save_baseline=save_baseline,
                progress=typer.echo,
            )
        except (ConfigError, WordDataMissing) as e:
            _fail(str(e), 2)
        except Fatal as e:
            _fail(str(e), 1)
    typer.echo("")
    for line, value in report.summary.items():
        typer.echo(f"{line}: {value}")
    if report.worse:
        which = "the baseline it replaced" if report.saved_as_baseline else "the baseline"
        typer.secho(f"Worse than {which}: {', '.join(report.worse)}", fg="red")
    if report.not_compared:
        typer.secho(report.not_compared, fg="yellow")
    typer.echo(
        f"Report: {report_path(settings.eval_reports_dir(report.model), name, report.model)}"
    )
    if report.unfinished:
        typer.secho(
            f"Not finished: {report.unfinished}\nRun the same command again to continue. "
            f"{KEEP_REQUESTS} requests a day are left for lessons.",
            fg="yellow",
        )
        raise typer.Exit(3)


@app.callback()
def main() -> None:
    """Japanese Daily Digest."""


if __name__ == "__main__":
    app()
