"""Run or resume one lesson generation: lock, run record, trace, checkpointer, graph."""

from __future__ import annotations

import fcntl
import sqlite3
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.state import CompiledStateGraph

from digest import db, db_articles, db_lessons
from digest.config import RUN_STEPS, ConfigError, Profile, Settings
from digest.grading.known import KnownWords
from digest.grading.terms import load_terms
from digest.grading.wordlist import WordList
from digest.graph.build import build_graph
from digest.graph.deps import Deps, NodeState
from digest.graph.nodes.curator import NoCandidates
from digest.graph.nodes.finalize import give_up_part
from digest.llm.budget import Budget
from digest.llm.caller import LLMCaller
from digest.llm.errors import InvalidOutput, LimitReached, LLMError, SpendingLimitReached
from digest.llm.factory import LLMClient, build_client
from digest.models import ItemStatus, KnownGrammar, KnownWord, Lesson, RunStatus, Source
from digest.prompts import Prompts
from digest.sources.tadoku import SourceError
from digest.speech.voicevox import SpeechEngine, Voicevox, load_reading_fixes
from digest.tracing import Tracer

_NODES_WITHOUT_LLM = {"annotate", "speech", "finalize", "reject", "package"}


def needs_llm(source: str) -> bool:
    """Whether lessons from a source use the models and the word data.

    Args:
        source: Source name.

    Returns:
        False for Tadoku, whose books are shown unmodified.
    """
    return source != Source.TADOKU


class RunLocked(Exception):
    pass


class ResumeError(Exception):
    """The run cannot be resumed. The message says why."""


class RemakeError(Exception):
    """The lesson cannot be made again. The message says why."""


LOCK_WAIT_SECONDS = 2.0


@contextmanager
def run_lock(path: Path, wait: float = LOCK_WAIT_SECONDS) -> Iterator[None]:
    """One generation at a time. The OS releases the lock if the process dies.

    lock_held takes the lock for a moment to test it, so a caller that wants to start a run
    waits briefly instead of failing on that.

    Args:
        path: Lock file.
        wait: Seconds to keep trying before giving up.

    Yields:
        Nothing. The lock is held inside the with block.

    Raises:
        RunLocked: If another process or thread holds the lock.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait
    with path.open("w") as f:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise RunLocked("Another lesson run is in progress.") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def lock_held(path: Path) -> bool:
    """Whether a generation is running, in this process or another one. Does not wait.

    Args:
        path: Lock file.

    Returns:
        True if the lock is taken.
    """
    try:
        with run_lock(path, wait=0):
            return False
    except RunLocked:
        return True


def new_run_id() -> str:
    """A new run id, which is also the id of the lesson it makes.

    Returns:
        12 hex characters.
    """
    return uuid.uuid4().hex[:12]


def connect_checkpoints(path: Path) -> sqlite3.Connection:
    """Open the checkpoint database without WAL (D42).

    SqliteSaver switches every database to WAL and has no option for it, so its pragma is ignored.

    Args:
        path: Database file.

    Returns:
        A connection for SqliteSaver.
    """

    def ignore_journal_mode(action: int, name: str | None, *_: str | None) -> int:
        ignored = action == sqlite3.SQLITE_PRAGMA and name == "journal_mode"
        return sqlite3.SQLITE_IGNORE if ignored else sqlite3.SQLITE_OK

    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.set_authorizer(ignore_journal_mode)
    return conn


def _thread(run_id: str) -> dict:
    """LangGraph config of a run."""
    return {"configurable": {"thread_id": run_id}}


def checkpoint_values(settings: Settings, run_id: str) -> dict | None:
    """Graph state at a run's last checkpoint.

    Args:
        settings: Settings.
        run_id: Run id.

    Returns:
        The state values, or None if the run has no checkpoint.
    """
    if not settings.checkpoint_path.exists():
        return None
    with closing(connect_checkpoints(settings.checkpoint_path)) as cconn:
        checkpoint = SqliteSaver(cconn).get(_thread(run_id))
    return checkpoint["channel_values"] if checkpoint else None


@dataclass
class RunOutcome:
    run_id: str
    status: RunStatus
    result: Lesson | None
    trace_url: str | None
    paused: LimitReached | None = None
    error: str | None = None
    resumable: bool = True


@dataclass(frozen=True)
class _Run:
    id: str
    source: str
    lesson_date: str  # ISO date
    target_level: str
    has_checkpoint: bool = False  # continues from it, instead of from the beginning
    first_state: dict = field(default_factory=dict)  # what a remake takes from the old run

    @property
    def config(self) -> dict:
        return _thread(self.id)


def run_lesson(
    settings: Settings,
    conn: sqlite3.Connection,
    *,
    source: str,
    lesson_date: date,
    target_level: str,
    resume_run_id: str | None = None,
    remake_lesson_id: str | None = None,
    progress: Callable[[str], None] = print,
    on_node: Callable[[str, NodeState], None] = lambda name, state: None,
    clients: dict[str, LLMClient] | None = None,
    tracer: Tracer | None = None,
    words: WordList | None = None,
    speech: SpeechEngine | None = None,
    checkpoint_conn: sqlite3.Connection | None = None,
    sleep: Callable[[float], None] | None = None,
) -> RunOutcome:
    """Start a new run, make a saved lesson again, or resume an unfinished run from its last
    checkpoint.

    The optional arguments after on_node replace the real dependencies in tests. Those that
    are given are not closed here; those built here are.

    Args:
        settings: Settings.
        conn: App database connection.
        source: Source name. Taken from the stored run when resuming, and from the lesson in a
            remake.
        lesson_date: Lesson date. A resumed run moves to it, so that a lesson finished a day
            later is that day's lesson.
        target_level: Target JLPT level. Taken from the stored run when resuming.
        resume_run_id: Run to continue instead of creating a new one. It starts from the
            beginning if it has no checkpoint yet: the server creates the run first, and a
            process can stop before the first checkpoint.
        remake_lesson_id: Lesson to make again from the same source text, in a new run.
        progress: Receives progress messages.
        on_node: Called when a graph node starts and when it is done.
        clients: LLM clients by short name of the model.
        tracer: Tracer.
        words: Word list.
        speech: Speech engine. Defaults to VOICEVOX with the voice chosen in the app.
        checkpoint_conn: Checkpoint database connection.
        sleep: Used for rate limit and retry waits.

    Returns:
        The outcome. Pauses at a limit and expected failures are reported in it. result is
        None unless this call finished the run.

    Raises:
        ResumeError: If resume_run_id does not exist, was started with other models, or is
            for a part that another run has finished since, or ended without a faithful draft.
        RemakeError: If the lesson cannot be made again. No run is created then.
        WordDataMissing: If words is not given and JMdict or the JLPT list is missing.
    """
    if resume_run_id:
        row = _stored_run(conn, resume_run_id, settings)
        if row["status"] == RunStatus.READY:
            return RunOutcome(resume_run_id, RunStatus.READY, None, row["trace_url"])
        run = _Run(row["id"], row["source"], lesson_date.isoformat(), row["target_level"])
        # None for a book, which goes on whatever the models are.
        settings = settings_of_run(settings, conn, row) or settings
    else:
        if remake_lesson_id:
            lesson_to_remake(conn, remake_lesson_id)
            source = db_lessons.lesson_source(conn, remake_lesson_id)
        settings = settings_for_new_run(settings, conn)
        run = _Run(new_run_id(), source, lesson_date.isoformat(), target_level)

    tracer = tracer or build_tracer(settings)
    # Everything this call opens is closed here, also when building the next part fails.
    with ExitStack() as stack:
        stack.callback(tracer.flush)
        adapted = needs_llm(run.source)
        if clients is None:
            clients = {}
            if adapted:
                settings.require_llm()
                specs = {s.name: s for s in (settings.step(name).spec for name in RUN_STEPS)}
                for name, spec in specs.items():
                    clients[name] = build_client(settings, spec)
                    stack.callback(clients[name].close)
        words = words or (WordList.load(settings) if adapted else WordList.from_entries([]))
        if speech is None:
            speech = stack.enter_context(
                build_speech(settings, db.voice_speaker(conn, settings.voicevox_speaker))
            )
        if checkpoint_conn is None:
            settings.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            checkpoint_conn = stack.enter_context(
                closing(connect_checkpoints(settings.checkpoint_path))
            )
        caller_kwargs = {"sleep": sleep} if sleep else {}
        deps = Deps(
            settings=settings,
            conn=conn,
            caller=LLMCaller(
                settings, Budget(conn, settings), clients, tracer, on_wait=progress, **caller_kwargs
            ),
            words=words,
            prompts=Prompts(settings.prompts_dir),
            tracer=tracer,
            speech=speech,
            lesson_date=run.lesson_date,
            scp_terms=load_terms(settings.scp_terms_path),
            known_grammar=[k.pattern for k in db_lessons.entries(conn, KnownGrammar)],
            known_words=KnownWords(
                (w.word, w.reading) for w in db_lessons.entries(conn, KnownWord)
            ),
            progress=progress,
            on_node=on_node,
        )
        graph = build_graph(deps, SqliteSaver(checkpoint_conn))
        if resume_run_id:
            _check_can_resume(conn, graph, run)
            snapshot = graph.get_state(run.config)
            run = replace(run, has_checkpoint=snapshot.created_at is not None)
            saved = snapshot.values.get("repairs_used", 0)
            deps.lost_repairs = max(0, db.count_repairs(conn, run.id) - saved)
            if not run.has_checkpoint and (remake := db.get_remake(conn, run.id)):
                run = replace(run, first_state=_first_state(graph, remake["lesson_id"]))
            db.update_run(
                conn,
                run.id,
                status=RunStatus.RUNNING,
                error=None,
                lesson_date=run.lesson_date,
            )
        else:
            if remake_lesson_id:
                run = replace(run, first_state=_first_state(graph, remake_lesson_id))
            db.create_run(
                conn,
                run_id=run.id,
                source=run.source,
                lesson_date=run.lesson_date,
                target_level=run.target_level,
                mode=settings.profile,
                models=settings.run_models(),
                remake_of=remake_lesson_id,
            )
        progress(f"Run {run.id}")
        return _traced_run(deps, graph, run)


def build_tracer(settings: Settings) -> Tracer:
    """Create the tracer. It does nothing without Langfuse keys.

    Args:
        settings: Settings.

    Returns:
        The tracer.
    """
    return Tracer(
        settings.langfuse_public_key,
        settings.langfuse_secret_key,
        settings.langfuse_base_url,
        settings.langfuse_public_url,
    )


def build_speech(settings: Settings, speaker: int | None = None) -> Voicevox:
    """Create the speech engine client. Does not connect. Close it after use.

    Args:
        settings: Settings.
        speaker: VOICEVOX style id. Defaults to speech.speaker in config.yaml; callers pass
            the voice chosen in the app (db.voice_speaker).

    Returns:
        The client.
    """
    return Voicevox(
        settings.voicevox_url,
        settings.voicevox_speaker if speaker is None else speaker,
        settings.audio_dir,
        load_reading_fixes(settings.data_dir / "readings.yaml"),
    )


def settings_for_new_run(settings: Settings, conn: sqlite3.Connection) -> Settings:
    """Choose the models of a new run. The caller stores them with the run, which keeps them.

    A step with a fallback uses it if today's requests might not last for the whole lesson: a
    check of every draft, and every repair.

    Args:
        settings: Settings.
        conn: App database connection.

    Returns:
        The settings, with the fallback if it is needed.
    """
    needed = settings.max_drafts + settings.max_repairs_per_run
    budget = Budget(conn, settings)
    for step in settings.profiles[settings.profile].values():
        if step.fallback and budget.usage(step.spec.model).remaining < needed:
            return settings.with_fallback()
    return settings


def settings_of_run(
    settings: Settings, conn: sqlite3.Connection, row: sqlite3.Row
) -> Settings | None:
    """The settings a stored run goes on with. A remake keeps the profile chosen for it, whatever is
    active now.

    Args:
        settings: Settings.
        conn: App database connection.
        row: Row of the runs table.

    Returns:
        The settings with the models the run was started with, or None if they changed since.
    """
    if db.get_remake(conn, row["id"]):
        try:
            settings = settings.with_profile(Profile(row["mode"]))
        except ConfigError:
            return None
    stored = db.run_models(conn, row["id"])
    options = (settings, settings.with_fallback())
    return next((s for s in options if s.run_models() == stored), None)


def can_continue_with(settings: Settings, conn: sqlite3.Connection, row: sqlite3.Row) -> bool:
    """Whether the models of a run are still the configured ones. The dev flag and the trace tags
    describe the whole run, so one run uses one set of models. Its fallback counts as configured.

    Args:
        settings: Settings.
        conn: App database connection.
        row: Row of the runs table.

    Returns:
        True if they are, or if the run needs none.
    """
    if not needs_llm(row["source"]):
        return True
    return settings_of_run(settings, conn, row) is not None


def _stored_run(conn: sqlite3.Connection, run_id: str, settings: Settings) -> sqlite3.Row:
    row = db.get_run(conn, run_id)
    if row is None:
        raise ResumeError(f"No run {run_id}.")
    if row["status"] != RunStatus.READY and not can_continue_with(settings, conn, row):
        if db.get_remake(conn, run_id):
            raise ResumeError(
                f"The models of the {row['mode']} profile were changed after remake {run_id} was "
                "started. Set them back to resume it, or remake the lesson again."
            )
        raise ResumeError(
            f"Run {run_id} was started with other models (profile {row['mode']}, now "
            f"{settings.profile}). Set them back in config.yaml to resume it, or start a new run."
        )
    return row


def lesson_to_remake(conn: sqlite3.Connection, lesson_id: str) -> Lesson:
    """Load a lesson that is to be made again. Its source text is not checked, see check_remake.

    Args:
        conn: App database connection.
        lesson_id: Lesson id.

    Returns:
        The lesson.

    Raises:
        RemakeError: If there is no such lesson, it is a book, or a newer one replaced it.
    """
    lesson = db_lessons.get_lesson(conn, lesson_id)
    if lesson is None:
        raise RemakeError(f"No lesson {lesson_id}.")
    if db_lessons.lesson_source(conn, lesson_id) == Source.TADOKU:
        raise RemakeError("A Tadoku book is shown unchanged, so it cannot be remade.")
    if newer := db_lessons.newer_lesson(conn, lesson_id):
        raise RemakeError(f"Lesson {lesson_id} is outdated. Remake the newer one, {newer}.")
    return lesson


def check_remake(settings: Settings, conn: sqlite3.Connection, lesson_id: str) -> Lesson:
    """Check everything a remake needs from its lesson, before a run is created.

    Args:
        settings: Settings.
        conn: App database connection.
        lesson_id: Lesson id.

    Returns:
        The lesson.

    Raises:
        RemakeError: As in lesson_to_remake, or if the source text is not in the checkpoint.
    """
    lesson = lesson_to_remake(conn, lesson_id)
    _source_part(checkpoint_values(settings, lesson_id) or {}, lesson_id)
    return lesson


# What split and the steps before it leave in the state.
_SOURCE_PART = (
    "catalog_item_id",
    "article",
    "part_index",
    "parts_total",
    "source_text",
    "marked_text",
)


def _source_part(values: dict, lesson_id: str) -> dict:
    """The source part of a lesson, from the graph state of the run that made it."""
    if missing := [key for key in _SOURCE_PART if key not in values]:
        raise RemakeError(
            f"The source text of lesson {lesson_id} is not in its checkpoint "
            f"(missing: {', '.join(missing)}), so it cannot be remade."
        )
    return {key: values[key] for key in _SOURCE_PART}


def _first_state(graph: CompiledStateGraph, lesson_id: str) -> dict:
    """What a remake of a lesson starts with."""
    return {"remake": True} | _source_part(graph.get_state(_thread(lesson_id)).values, lesson_id)


def _check_can_resume(conn: sqlite3.Connection, graph: CompiledStateGraph, run: _Run) -> None:
    """Stop if the run ended for good, or before spending requests on a part that a newer run
    has already finished."""
    snapshot = graph.get_state(run.config)
    if snapshot.values.get("status") == RunStatus.FAILED:
        raise ResumeError(f"{snapshot.values['error']} Start a new run.")
    if not set(snapshot.next) - _NODES_WITHOUT_LLM:
        return  # no LLM work left
    if part_finished(conn, snapshot.values):
        raise ResumeError(
            f'Part {snapshot.values["part_index"] + 1} of "{snapshot.values["article"]["title"]}" '
            f"was finished by another run, so run {run.id} has nothing left to do. Start a new run."
        )


def part_finished(conn: sqlite3.Connection, values: dict) -> bool:
    """Whether another run has finished the part a run works on, so that it has nothing left to do.

    Args:
        conn: App database connection.
        values: Graph state, as from checkpoint_values.

    Returns:
        True if it has. False also when the run has no article yet, and for a remake, whose part
        was finished before it started.
    """
    if values.get("remake"):
        return False
    item_id = values.get("catalog_item_id")
    item = db_articles.get_catalog_item(conn, item_id) if item_id else None
    return item is not None and (
        item.status == ItemStatus.USED or item.parts_done > values.get("part_index", 0)
    )


def _traced_run(deps: Deps, graph: CompiledStateGraph, run: _Run) -> RunOutcome:
    settings = deps.settings
    tags = [
        f"source:{run.source}",
        f"level:{run.target_level}",
        f"mode:{settings.profile}",
        *(f"{step}:{model}" for step, model in settings.run_models().items()),
        *(f"prompt:{t}" for t in deps.prompts.tags(run.source)),
    ]
    with deps.tracer.run(
        name="daily-lesson",
        run_id=run.id,
        tags=tags,
        metadata={
            "source": run.source,
            "target_level": run.target_level,
            "mode": settings.profile,
            "lesson_date": run.lesson_date,
        },
        input={
            "source": run.source,
            "target_level": run.target_level,
            "resume": run.has_checkpoint,
        },
    ) as trace:
        deps.trace = trace
        if trace.trace_id:
            db.update_run(deps.conn, run.id, trace_id=trace.trace_id, trace_url=trace.url)
        return _invoke(deps, graph, run, trace.url)


def _invoke(deps: Deps, graph: CompiledStateGraph, run: _Run, trace_url: str | None) -> RunOutcome:
    """Run the graph and record how it ended."""
    graph_input = None  # continue from the checkpoint
    if not run.has_checkpoint:
        # Plain strings instead of enum members, see graph/state.py.
        graph_input = {
            "run_id": run.id,
            "lesson_date": run.lesson_date,
            "source": str(run.source),
            "target_level": run.target_level,
            "mode": str(deps.settings.profile),
            "drafts": [],
            "grade_reports": [],
            "repairs_used": 0,
            "status": RunStatus.RUNNING.value,
            **run.first_state,
        }
    try:
        final = graph.invoke(graph_input, run.config)
    except LimitReached as e:
        spending = isinstance(e, SpendingLimitReached)
        status = RunStatus.PAUSED_SPENDING if spending else RunStatus.PAUSED_QUOTA
        db.update_run(deps.conn, run.id, status=status, error=str(e))
        return RunOutcome(run.id, status, None, trace_url, paused=e)
    except (LLMError, NoCandidates, SourceError) as e:
        # Expected failures: recorded, and resumable from the last checkpoint.
        if isinstance(e, InvalidOutput) or (isinstance(e, SourceError) and e.gone):
            _mark_item_failed(deps, graph, run)
        error = f"{type(e).__name__}: {e}"
        db.update_run(deps.conn, run.id, status=RunStatus.FAILED, error=error)
        return RunOutcome(run.id, RunStatus.FAILED, None, trace_url, error=error)
    except KeyboardInterrupt:
        db.update_run(deps.conn, run.id, status=RunStatus.INTERRUPTED, error="Stopped by the user")
        deps.progress(f"Interrupted. Resume with: digest run --resume {run.id}")
        raise
    except Exception as e:
        db.update_run(deps.conn, run.id, status=RunStatus.FAILED, error=f"{type(e).__name__}: {e}")
        raise

    if final["status"] == RunStatus.FAILED:
        error = final["error"]
        db.update_run(deps.conn, run.id, status=RunStatus.FAILED, error=error)
        return RunOutcome(run.id, RunStatus.FAILED, None, trace_url, error=error, resumable=False)

    result = Lesson.model_validate(final["result"])
    db.update_run(
        deps.conn,
        run.id,
        status=RunStatus.READY,
        article_id=result.article_id,
        part_index=final["part_index"],
    )
    return RunOutcome(run.id, RunStatus.READY, result, trace_url)


def _mark_item_failed(deps: Deps, graph: CompiledStateGraph, run: _Run) -> None:
    """Take an article the model cannot process, or a book that is no longer online, out of
    the way of new runs. A longer text gets a second try first.

    Other errors (outage, bad key) are not the article's fault and leave it alone.
    """
    state = graph.get_state(run.config).values
    if state.get("catalog_item_id") is None:
        return
    give_up_part(state, deps)
    deps.progress("Resuming this run also tries it again.")
