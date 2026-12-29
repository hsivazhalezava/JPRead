"""Background work of the server: lesson runs, first-start downloads and the daily schedule.

One generation runs at a time, on its own thread. The file lock in runner.run_lock also keeps
the CLI and the server from running at the same time. Progress messages go into an event log
per run, which GET /api/runs/{id}/events streams.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from collections.abc import Callable
from contextlib import ExitStack, closing
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from digest import db, db_articles, db_lessons
from digest.api.schemas import (
    RunEvent,
    RunOut,
    SetupItem,
    SetupOut,
    SetupState,
    UnfinishedRun,
)
from digest.config import Profile, Settings
from digest.grading.jmdict import jmdict_path
from digest.grading.wordlist import WordList, require_word_data
from digest.graph.deps import NodeState
from digest.llm.budget import next_month, next_reset
from digest.models import DEFAULT_SOURCE, ItemStatus, RunStatus, Source
from digest.runner import (
    ResumeError,
    can_continue_with,
    check_remake,
    checkpoint_values,
    lock_held,
    needs_llm,
    new_run_id,
    part_finished,
    run_lesson,
    run_lock,
    settings_for_new_run,
    settings_of_run,
)

log = logging.getLogger(__name__)

FAILED_SHOWN_FOR = timedelta(days=2)
KEPT_LOGS = 5  # event logs kept for browsers that reconnect; older runs show their stored status


class EventLog:
    """Events of one run, kept in memory so a client that connects late gets all of them."""

    def __init__(self) -> None:
        self.events: list[RunEvent] = []
        self.done = False
        self._cond = threading.Condition()
        self._node: str | None = None

    def add(self, type: Literal["node", "progress", "status"], **fields: Any) -> None:
        """Append an event and wake the readers.

        Args:
            type: Event type.
            **fields: Other RunEvent fields.
        """
        with self._cond:
            self.events.append(RunEvent(seq=len(self.events), type=type, **fields))
            self._cond.notify_all()

    def progress(self, message: str) -> None:
        """Append a progress message. It belongs to the node that started last.

        Args:
            message: Message from the graph.
        """
        log.info("%s", message)
        self.add("progress", node=self._node, message=message)

    def node(self, name: str, state: NodeState) -> None:
        """Append the start or end of a graph node.

        Args:
            name: Node name, as in graph/build.py.
            state: Whether it started or is done.
        """
        self._node = name
        self.add("node", node=name, state=state)

    def close(self) -> None:
        """Mark the log complete. Readers stop after the last event."""
        with self._cond:
            self.done = True
            self._cond.notify_all()

    def wait(self, after: int, timeout: float) -> tuple[list[RunEvent], bool]:
        """Events after a position, waiting up to timeout if there are none yet.

        Args:
            after: Number of events the reader has already seen.
            timeout: Seconds to wait.

        Returns:
            The new events, and whether the log is complete.
        """
        with self._cond:
            if len(self.events) <= after and not self.done:
                self._cond.wait(timeout)
            return self.events[after:], self.done


class RunManager:
    """Starts lesson runs on a background thread and keeps their event logs."""

    def __init__(
        self,
        settings: Settings,
        *,
        check_words: Callable[[], None] | None = None,
        load_words: Callable[[], WordList] | None = None,
        run_options: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        """Create the manager.

        Args:
            settings: Settings.
            check_words: Raises WordDataMissing if the word data is not there. Defaults to
                checking that the downloaded files exist.
            load_words: Loads the word list, on the run's thread. Defaults to the downloaded
                data.
            run_options: Extra keyword arguments for runner.run_lesson, for tests.
        """
        self.settings = settings
        self._check_words = check_words or (lambda: require_word_data(settings))
        self._load_words = load_words or (lambda: WordList.load(settings))
        self._run_options = run_options or dict
        self._logs: dict[str, EventLog] = {}
        self._active: str | None = None
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []

    @property
    def active(self) -> str | None:
        """Id of the run this server is generating, if any."""
        return self._active

    def event_log(self, run_id: str) -> EventLog | None:
        """Event log of a run started by this server.

        Args:
            run_id: Run id.

        Returns:
            The log, or None if this server has not run it.
        """
        return self._logs.get(run_id)

    def start(
        self,
        *,
        lesson_date: date,
        resume_run_id: str | None = None,
        source: str = DEFAULT_SOURCE,
        remake_lesson_id: str | None = None,
        level: str | None = None,
        profile: Profile | None = None,
    ) -> str:
        """Start a new run, or resume one, on a background thread.

        Args:
            lesson_date: Lesson date. A resumed run moves to it.
            resume_run_id: Run to resume instead.
            source: Source of a new run. A resumed run keeps its own, and a remake that of its
                lesson.
            remake_lesson_id: Lesson to make again, in a new run.
            level: Target level of a new run. Defaults to that of the lesson in a remake, and else
                to the one set in the app.
            profile: Profile of a new run. Defaults to the one in use.

        Returns:
            The run id. Its row is in the runs table already.

        Raises:
            ConfigError: If an LLM key, model or limit is wrong.
            WordDataMissing: If the word data is missing.
            RunLocked: If a run is in progress here or in the CLI.
            LookupError: If resume_run_id does not exist.
            RemakeError: If the lesson cannot be made again.
        """
        settings = self.settings.with_profile(profile) if profile else self.settings
        if resume_run_id is not None:
            with closing(db.connect(self.settings.db_path)) as conn:
                row = db.get_run(conn, resume_run_id)
                if row is None:
                    raise LookupError(f"No run {resume_run_id}.")
                settings = settings_of_run(settings, conn, row) or settings
            source = row["source"]
        if needs_llm(source):
            settings.require_llm()
            self._check_words()  # loaded on the run's thread: it can take seconds the first time
        stack = ExitStack()
        stack.enter_context(run_lock(self.settings.data_dir / "run.lock"))
        try:
            with closing(db.connect(self.settings.db_path)) as conn:
                if remake_lesson_id is not None:
                    lesson = check_remake(settings, conn, remake_lesson_id)
                    level = level or lesson.target_level
                    source = db_lessons.lesson_source(conn, remake_lesson_id)
                level = level or db.target_level(conn, self.settings.default_level)
                if resume_run_id is None:
                    # Stored before the thread starts, so no failure there can lose the run.
                    run_id = new_run_id()
                    db.create_run(
                        conn,
                        run_id=run_id,
                        source=source,
                        lesson_date=lesson_date.isoformat(),
                        target_level=level,
                        mode=settings.profile,
                        models=settings_for_new_run(settings, conn).run_models(),
                        remake_of=remake_lesson_id,
                    )
                else:
                    run_id = resume_run_id
            events = EventLog()
            with self._lock:
                self._logs.pop(run_id, None)  # a resumed run becomes the newest
                self._logs[run_id] = events
                for old in list(self._logs)[:-KEPT_LOGS]:
                    del self._logs[old]
                self._active = run_id
            thread = threading.Thread(
                target=self._work,
                kwargs={
                    "stack": stack,
                    "events": events,
                    "run_id": run_id,
                    "source": source,
                    "lesson_date": lesson_date,
                    "level": level,
                },
                name=f"run-{run_id}",
                daemon=True,  # a stopped server leaves the run "interrupted", resumable later
            )
            self._threads = [t for t in self._threads if t.is_alive()] + [thread]
            thread.start()
        except BaseException:
            with self._lock:
                self._active = None
            stack.close()
            raise
        return run_id

    def end_streams(self) -> None:
        """End every open event stream, because the server is stopping. A stream waits for the
        next event on a worker thread, which would keep the process alive until the run ends."""
        with self._lock:
            logs = list(self._logs.values())
        for events in logs:
            events.close()

    def join(self, timeout: float | None = None) -> None:
        """Wait for the started runs to end. For tests and shutdown.

        Args:
            timeout: Seconds to wait for each run.
        """
        for thread in self._threads:
            thread.join(timeout)

    def _work(
        self,
        *,
        stack: ExitStack,
        events: EventLog,
        run_id: str,
        source: str,
        lesson_date: date,
        level: str,
    ) -> None:
        """Body of a run's thread. Whatever fails, the lock is released and the stream ends."""
        events.add("status", status=RunStatus.RUNNING)
        try:
            with closing(db.connect(self.settings.db_path)) as conn:
                self._generate(conn, events, run_id, source, lesson_date, level)
        except ResumeError as e:
            events.add("status", status=RunStatus.FAILED, error=str(e))
        except Exception as e:
            log.exception("Run %s failed", run_id)
            error = f"{type(e).__name__}: {e}"
            events.add("status", status=RunStatus.FAILED, error=error)
        finally:
            with self._lock:
                self._active = None
            stack.close()
            events.close()

    def _generate(
        self,
        conn: sqlite3.Connection,
        events: EventLog,
        run_id: str,
        source: str,
        lesson_date: date,
        level: str,
    ) -> None:
        try:
            outcome = run_lesson(
                self.settings,
                conn,
                source=source,
                lesson_date=lesson_date,
                target_level=level,
                resume_run_id=run_id,
                progress=events.progress,
                on_node=events.node,
                words=self._load_words() if needs_llm(source) else None,
                **self._run_options(),
            )
        except ResumeError:
            raise  # the stored run keeps its status
        except Exception as e:
            # run_lesson records failures of the graph, but not of what it needs before that.
            db.update_run(conn, run_id, status=RunStatus.FAILED, error=f"{type(e).__name__}: {e}")
            raise
        events.add(
            "status",
            status=outcome.status,
            error=outcome.error or (str(outcome.paused) if outcome.paused else None),
            resets_at=outcome.paused.resets_at if outcome.paused else None,
        )


def article_failed(settings: Settings, conn: sqlite3.Connection, run_id: str) -> bool:
    """Whether the run's article was given up on, so that new runs skip it.

    Args:
        settings: Settings.
        conn: Database connection.
        run_id: Run id.

    Returns:
        True if it was. Resuming the run would try the same article again. False for a remake: its
        part has a lesson, also if a later part was given up on.
    """
    if db.get_remake(conn, run_id):
        return False
    item_id = (checkpoint_values(settings, run_id) or {}).get("catalog_item_id")
    item = db_articles.get_catalog_item(conn, item_id) if item_id else None
    return item is not None and item.status == ItemStatus.FAILED


# When a paused run can go on, from the time it paused.
_RESETS = {RunStatus.PAUSED_QUOTA: next_reset, RunStatus.PAUSED_SPENDING: next_month}


def run_out(
    settings: Settings, conn: sqlite3.Connection, row: sqlite3.Row, manager: RunManager
) -> RunOut:
    """API view of a run, with what the stored status leaves out.

    Args:
        settings: Settings.
        conn: Database connection.
        row: Row of the runs table.
        manager: Run manager.

    Returns:
        The run.
    """
    status = RunStatus(row["status"])
    error: str | None = row["error"]
    active = manager.active == row["id"]
    if active:
        # A resumed run keeps its old status until the word list is loaded, which takes seconds.
        status, error = RunStatus.RUNNING, None
    elif status == RunStatus.RUNNING:
        # Either the CLI is running it, or the process stopped without updating the row.
        active = manager.active is None and lock_held(settings.data_dir / "run.lock")
        if not active:
            status = RunStatus.INTERRUPTED
    if not can_continue_with(settings, conn, row):
        resumable = False  # runner._stored_run refuses it
    elif status in (*_RESETS, RunStatus.INTERRUPTED):
        resumable = not active
    elif status == RunStatus.FAILED:
        values = checkpoint_values(settings, row["id"])
        resumable = values is not None and values.get("status") != RunStatus.FAILED
    else:
        resumable = False
    updated_at = datetime.fromisoformat(row["updated_at"])
    remake = db.get_remake(conn, row["id"])
    return RunOut(
        id=row["id"],
        source=row["source"],
        lesson_date=row["lesson_date"],
        target_level=row["target_level"],
        mode=row["mode"],
        status=status,
        error=error,
        active=active,
        resumable=resumable,
        resets_at=_RESETS[status](updated_at) if status in _RESETS else None,
        trace_url=row["trace_url"],
        is_remake=remake is not None,
        remade_from_id=remake["lesson_id"] if remake else None,
        remade_from_date=remake["lesson_date"] if remake else None,
        started_at=row["started_at"],
        updated_at=updated_at,
    )


def run_of_day(
    settings: Settings, conn: sqlite3.Connection, day: date, manager: RunManager
) -> RunOut | None:
    """The run that Today shows, and that a new start and the scheduler look at: the most recently
    updated one of the day.

    A remake that stopped is skipped. It waits in the Library, and must not be resumed in place of
    today's lesson.

    Args:
        settings: Settings.
        conn: Database connection.
        day: Lesson date.
        manager: Run manager.

    Returns:
        The run, or None if there is none.
    """
    for row in db.runs_for_date(conn, day.isoformat()):
        run = run_out(settings, conn, row, manager)
        if run.status in (RunStatus.RUNNING, RunStatus.READY) or not run.is_remake:
            return run
    return None


def unfinished_runs(
    settings: Settings, conn: sqlite3.Connection, manager: RunManager, now: datetime
) -> list[UnfinishedRun]:
    """Paused and interrupted runs of any day, and runs that failed lately.

    Args:
        settings: Settings.
        conn: Database connection.
        manager: Run manager.
        now: Current time. Failed runs are listed for FAILED_SHOWN_FOR, and kept after that.

    Returns:
        The runs, most recently updated first. Left out are the run in progress, and runs
        whose part another run has finished, because they cannot continue.
    """
    failed_since = (now - FAILED_SHOWN_FOR).isoformat(timespec="seconds")
    found = []
    for row in db.unfinished_runs(conn, failed_since=failed_since):
        run = run_out(settings, conn, row, manager)
        values = checkpoint_values(settings, run.id) or {}
        title = (values.get("article") or {}).get("title")
        if title is None and run.remade_from_id:  # it stopped before its first checkpoint
            title = db_lessons.get_lesson(conn, run.remade_from_id).title
        finished = part_finished(conn, values)
        if run.status == RunStatus.RUNNING or (run.status != RunStatus.FAILED and finished):
            continue
        found.append(
            UnfinishedRun(
                run=run,
                title=title,
                can_continue=run.resumable
                and not finished
                and not article_failed(settings, conn, run.id),
            )
        )
    return found


def _download(settings: Settings, item: SetupItem) -> None:
    from digest.grading import jmdict
    from digest.sources import scp_jp, wikinews

    downloads, user_agent = settings.downloads_dir, settings.user_agent
    if item == "jmdict":
        jmdict.fetch_jmdict(downloads, user_agent)
    elif item == "scp":
        dataset = scp_jp.ensure_dataset(downloads, user_agent)
        with closing(db.connect(settings.db_path)) as conn:
            scp_jp.import_dataset(conn, dataset)
    else:
        dump = wikinews.ensure_dump(downloads, settings.wikinews_dump_date, user_agent)
        with closing(db.connect(settings.db_path)) as conn:
            wikinews.import_dump(conn, dump)


class Setup:
    """Checks for the data a run needs, and downloads what can be downloaded."""

    def __init__(
        self,
        settings: Settings,
        *,
        download: Callable[[Settings, SetupItem], None] = _download,
    ) -> None:
        """Create the setup check.

        Args:
            settings: Settings.
            download: Downloads one item. Replaced in tests.
        """
        self.settings = settings
        self._download = download
        self.state: SetupState = "idle"
        self.message: str | None = None

    def missing(self) -> list[SetupItem]:
        """Data that is not there yet.

        Returns:
            The missing items.
        """
        with closing(db.connect(self.settings.db_path)) as conn:
            news = bool(db_articles.catalog_counts(conn, Source.WIKINEWS))
            stories = bool(db_articles.catalog_counts(conn, Source.SCP_JP))
        out: list[SetupItem] = []
        if not news:
            out.append("wikinews")
        if not jmdict_path(self.settings.downloads_dir).exists():
            out.append("jmdict")
        if not stories:  # after what every lesson needs: it is the largest download
            out.append("scp")
        if not self.settings.word_list_path.exists():
            out.append("word_list")
        return out

    def run(self) -> None:
        """Download and import what is missing, if auto_download is on. Never raises."""
        try:
            todo = [i for i in self.missing() if i != "word_list"]
            if not todo or not self.settings.auto_download:
                return
            self.state = "running"
            for item in todo:
                self.message = f"Downloading {item}"
                log.info("Setup: downloading %s", item)
                self._download(self.settings, item)
        except Exception as e:
            log.exception("Setup failed")
            self.state, self.message = "failed", f"{self.message or 'Setup check'} failed: {e}"
            return
        self.state, self.message = "done", None

    def out(self) -> SetupOut:
        """API view.

        Returns:
            The setup status.
        """
        return SetupOut(
            state=self.state,
            message=self.message,
            missing=self.missing(),
        )


class Scheduler:
    """Only when app.schedule is on (it is off by default): on start, and then every
    schedule_minutes, makes sure today's lesson exists. It resumes an
    interrupted run, or one paused at a limit once that has reset, also from an earlier day.
    If there is none, it starts a new run. A failed run is left for the learner to retry, so a
    broken article or an outage does not use up the day's requests, and so is a remake."""

    def __init__(
        self,
        settings: Settings,
        manager: RunManager,
        setup: Setup,
        *,
        today: Callable[[], date] = date.today,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        """Create the scheduler. Nothing runs until start.

        Args:
            settings: Settings.
            manager: Run manager.
            setup: Setup check, run first.
            today: Today's lesson date.
            now: Current time, for quota resets.
        """
        self.settings = settings
        self.manager = manager
        self.setup = setup
        self.today = today
        self.now = now
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Run the setup, then the schedule if it is on, on a background thread."""
        self._thread = threading.Thread(target=self._loop, name="scheduler", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop after the current step and wait for it. A running lesson continues.

        Args:
            timeout: Seconds to wait. A download that takes longer is left to end with the
                process, as the thread is a daemon.
        """
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _loop(self) -> None:
        self.setup.run()
        if not self.settings.schedule:
            return
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("Scheduled check failed")
            self._stop.wait(self.settings.schedule_minutes * 60)

    def tick(self) -> str | None:
        """Make sure today's lesson exists or is being made.

        Returns:
            Id of the run started or resumed, or None if nothing was needed or possible.
        """
        # It starts Wikinews lessons, which do not need the SCP works.
        if self.manager.active or set(self.setup.missing()) - {"scp"}:
            return None
        day = self.today()
        with closing(db.connect(self.settings.db_path)) as conn:
            if db_lessons.latest_lesson_for_date(conn, day.isoformat()):
                return None
            run = run_of_day(self.settings, conn, day, self.manager)
            if run and run.status in (RunStatus.FAILED, RunStatus.RUNNING):
                return None
            unfinished = [
                u
                for u in unfinished_runs(self.settings, conn, self.manager, self.now())
                if not u.run.is_remake
            ]
        resumable = (u.run for u in unfinished if u.run.resumable)
        waiting = next((r for r in resumable if r.status != RunStatus.FAILED), None)
        if waiting and waiting.resets_at and self.now() < waiting.resets_at:
            return None
        resume = waiting.id if waiting else None
        try:
            run_id = self.manager.start(lesson_date=day, resume_run_id=resume)
        except Exception as e:
            log.warning("Scheduled run not started: %s", e)
            return None
        log.info("Scheduled run %s %s", "resumed" if resume else "started", run_id)
        return run_id
