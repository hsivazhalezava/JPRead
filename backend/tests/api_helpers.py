"""Fixtures, client and fakes of the API tests. tests/conftest.py loads it as a pytest plugin."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from digest import db, db_articles
from digest.api.app import create_app
from digest.api.jobs import RunManager, Setup
from digest.config import Settings
from digest.grading.jmdict import jmdict_path
from digest.grading.wordlist import WordList
from digest.llm.errors import RateLimited
from digest.models import ListedBook
from digest.sources import tadoku
from digest.tracing import Tracer
from tests.conftest import (
    CLEAN_GRAMMAR,
    EASY_SENTENCE,
    SOURCE_TEXT,
    FakeClient,
    FakeSpeech,
    add_article,
    pick_first_candidate,
    tadoku_book_page,
    text_of_ratio,
    translate_all,
)

DAY = date(2026, 12, 17)


YESTERDAY = "2026-12-16"


EASY = {"text": text_of_ratio(EASY_SENTENCE, SOURCE_TEXT, 0.78), "topic_words": []}


@pytest.fixture
def api_settings(make_settings: Callable[..., Settings]) -> Callable[..., Settings]:
    """Settings without per-minute limits, so runs never wait on the real clock.

    Args:
        make_settings: Settings factory.

    Returns:
        A factory taking env overrides.
    """

    def make(**env: str) -> Settings:
        s = make_settings(**env)
        return replace(s, limits={m: replace(lim, rpm=None) for m, lim in s.limits.items()})

    return make


@pytest.fixture
def speech(settings: Settings) -> FakeSpeech:
    """Speech engine that is up. The app's speech factory sets its voice.

    Args:
        settings: Test settings.

    Returns:
        The engine.
    """
    return FakeSpeech(settings.audio_dir)


def use_voice(engine: FakeSpeech) -> Callable[[int], FakeSpeech]:
    """The app's speech factory: the shared engine, set to the requested voice.

    Args:
        engine: Speech engine.

    Returns:
        The factory.
    """

    def make(speaker: int) -> FakeSpeech:
        engine.speaker = speaker
        return engine

    return make


def fake_run_options(settings: Settings, speech: FakeSpeech) -> Callable[[], dict[str, Any]]:
    """run_lesson arguments for a run that passes first time.

    Args:
        settings: Settings.
        speech: Speech engine.

    Returns:
        A function giving fresh clients for each run.
    """

    def options() -> dict[str, Any]:
        main = FakeClient(
            "gemini",
            settings.models["main"].model,
            script={"SimplifiedText": [EASY]},
            defaults={"FidelityCheck": {"issues": []}, "Translation": translate_all},
        )
        lite = FakeClient(
            "gemini",
            settings.models["lite"].model,
            defaults={
                "CuratorChoice": pick_first_candidate,
                "ContentCheck": {"found": []},
                "GrammarCheck": CLEAN_GRAMMAR,
            },
        )
        return {
            "clients": {"main": main, "lite": lite},
            "tracer": Tracer(),
            "speech": speech,
            "sleep": lambda s: None,
        }

    return options


@dataclass
class Fakes:
    """What the runs of a test client use. A test replaces a field to change the next run."""

    run_options: Callable[[], dict[str, Any]]
    load_words: Callable[[], WordList]
    check_words: Callable[[], None] = lambda: None
    coach: FakeClient = field(default_factory=lambda: FakeClient("gemini", "lite"))
    scores: list[dict[str, Any]] = field(default_factory=list)


class ScoreTracer(Tracer):
    """No-op tracer that keeps the scores."""

    def __init__(self, scores: list[dict[str, Any]]) -> None:
        super().__init__()
        self._scores = scores

    def score(self, trace: Any, name: str, value: float, **options: Any) -> None:
        """Record a score.

        Args:
            trace: Ignored.
            name: Score name.
            value: Score value.
            **options: Comment and score id.
        """
        self._scores.append({"name": name, "value": value, **options})


class ApiClient(TestClient):
    """Test client with the parts of the app that tests look at or change."""

    def __init__(self, app: FastAPI, manager: RunManager, settings: Settings, fakes: Fakes) -> None:
        super().__init__(app)
        self.manager = manager
        self.settings = settings
        self.fakes = fakes


@pytest.fixture
def make_client(
    api_settings: Callable[..., Settings], words: WordList, speech: FakeSpeech
) -> Iterator[Callable[..., ApiClient]]:
    """Factory for a test client whose runs use the fake LLM.

    Args:
        api_settings: Settings factory.
        words: Word list.
        speech: Speech engine.

    Yields:
        A function taking env overrides.
    """
    clients: list[ApiClient] = []

    def make(**env: str) -> ApiClient:
        settings = api_settings(**env)
        fakes = Fakes(run_options=fake_run_options(settings, speech), load_words=lambda: words)
        manager = RunManager(
            settings,
            check_words=lambda: fakes.check_words(),
            load_words=lambda: fakes.load_words(),
            run_options=lambda: fakes.run_options(),
        )
        for path in (settings.word_list_path, jmdict_path(settings.downloads_dir)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        setup = Setup(settings, download=lambda s, item: None)
        app = create_app(
            settings,
            manager=manager,
            setup=setup,
            today=lambda: DAY,
            speech=use_voice(speech),
            client=lambda role: fakes.coach,
            tracer=ScoreTracer(fakes.scores),
            background=False,
        )
        client = ApiClient(app, manager, settings, fakes)
        clients.append(client)
        return client

    yield make
    for c in clients:
        c.manager.join(10)


@pytest.fixture
def client(make_client: Callable[..., ApiClient], conn: sqlite3.Connection) -> ApiClient:
    """Test client with one article to choose from.

    Args:
        make_client: Client factory.
        conn: Database connection.

    Returns:
        The client.
    """
    add_article(conn)
    return make_client()


# Models of the main profile in the test config.
MAIN_MODELS = {
    "curator": "gemini-3.5-flash-lite",
    "content_check": "gemini-3.5-flash-lite",
    "simplifier": "gemini-4-hydrogen",
    "grammar_check": "gemini-3.5-flash-lite",
    "fidelity_check": "gemini-4-hydrogen",
    "translator": "gemini-4-hydrogen",
}


def stored_run(conn: sqlite3.Connection, run_id: str, source: str = "wikinews") -> None:
    """A run row as another process leaves it: status "running", and no checkpoint.

    Args:
        conn: Database connection.
        run_id: Run id.
        source: Source of the run.
    """
    db.create_run(
        conn,
        run_id=run_id,
        source=source,
        lesson_date=DAY.isoformat(),
        target_level="N3",
        mode="main",
        models=MAIN_MODELS,
    )


def start_and_wait(client: ApiClient, **body: Any) -> str:
    """Start a run through the API and wait for it to end.

    Args:
        client: Test client.
        **body: Request body.

    Returns:
        The run id.
    """
    r = client.post("/api/runs", json=body)
    assert r.status_code == 202, r.text
    client.manager.join(10)
    return r.json()["id"]


def sse(client: ApiClient, run_id: str, **headers: str) -> list[dict]:
    """Read a run's event stream to the end.

    Args:
        client: Test client.
        run_id: Run id.
        **headers: Request headers.

    Returns:
        The events' data.
    """
    with client.stream("GET", f"/api/runs/{run_id}/events", headers=headers) as r:
        assert r.status_code == 200
        body = r.read().decode()
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def unusable_drafts(client: ApiClient, speech: FakeSpeech) -> Callable[[], dict[str, Any]]:
    """run_lesson arguments for a run whose drafts can never be used.

    Args:
        client: Test client.
        speech: Speech engine.

    Returns:
        A function giving fresh clients for each run.
    """
    options = fake_run_options(client.settings, speech)

    def make() -> dict[str, Any]:
        o = options()
        o["clients"]["main"].script = {"SimplifiedText": ["", ""]}  # the answer and its repair
        return o

    return make


def paused_yesterday(client: ApiClient, conn: sqlite3.Connection) -> str:
    """Pause a run at the simplifier, then date it one day back.

    Args:
        client: Test client. Its next runs have quota again.
        conn: Database connection.

    Returns:
        The run id.
    """
    good = client.fakes.run_options

    def quota_used_up() -> dict[str, Any]:
        o = good()
        o["clients"]["main"].script = {"SimplifiedText": [RateLimited("day", None, "429")]}
        return o

    client.fakes.run_options = quota_used_up
    run_id = start_and_wait(client, lesson_date=YESTERDAY)
    client.fakes.run_options = good
    return run_id


JMDICT = """<JMdict>
<entry><k_ele><keb>会社</keb></k_ele><r_ele><reb>かいしゃ</reb></r_ele>
<sense><gloss>company</gloss></sense></entry>
<entry><k_ele><keb>容疑</keb></k_ele><r_ele><reb>ようぎ</reb></r_ele>
<sense><gloss>suspicion</gloss></sense></entry>
<entry><k_ele><keb>者</keb></k_ele><r_ele><reb>しゃ</reb></r_ele>
<sense><gloss>person</gloss></sense></entry>
</JMdict>""".encode()


@pytest.fixture
def book_files(
    settings: Settings, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> dict[str, bytes]:
    """One listed book whose files are already downloaded.

    Args:
        settings: Test settings.
        conn: Database connection.
        monkeypatch: Pytest monkeypatch.

    Returns:
        The files by name.
    """
    listed_at = datetime.now(UTC).isoformat()
    book = ListedBook(id=1, title="本", level=2, narrated=True)
    db_articles.replace_tadoku_books(conn, [book], listed_at=listed_at)
    files = {"be.pdf": b"%PDF-1.7 book", "ba.mp3": b"ID3 narration"}
    folder = settings.downloads_dir / "tadoku"
    folder.mkdir(parents=True)
    for name, content in files.items():
        (folder / name).write_bytes(content)

    def book_page(url: str, **kwargs: object) -> httpx.Response:
        return httpx.Response(200, text=tadoku_book_page("b"), request=httpx.Request("GET", url))

    def no_download(*args: object, **kwargs: object) -> None:
        raise AssertionError("the files are already there")

    monkeypatch.setattr(tadoku.httpx, "get", book_page)
    monkeypatch.setattr(tadoku.httpx, "stream", no_download)
    monkeypatch.setattr(tadoku, "PAUSE_SECONDS", 0)
    return files


def comments(*verdicts: tuple[int, bool]) -> dict:
    """A coach answer.

    Args:
        *verdicts: Sentence numbers and whether the meaning is right.

    Returns:
        A CoachAnswer as a dict.
    """
    return {
        "feedback": [
            {
                "sentence": n,
                "is_translation": True,
                "comment": f"Comment {n}.",
                "meaning_ok": ok,
                "close": ok,
            }
            for n, ok in verdicts
        ]
    }


def send_to_coach(client: ApiClient, lesson_id: str, **translations: str) -> httpx.Response:
    """Ask for feedback.

    Args:
        client: Test client.
        lesson_id: Lesson id.
        **translations: Translations by sentence, as s1, s2 and so on.

    Returns:
        The response.
    """
    body = [{"sentence": int(k[1:]), "translation": v} for k, v in translations.items()]
    return client.post(f"/api/lessons/{lesson_id}/coach_feedback", json={"translations": body})
