"""Tadoku books: the list, the choice, and that a book is shown as it was published."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from langgraph.graph import START
from typer.testing import CliRunner

from digest import cli, db_articles, db_lessons
from digest.config import Settings
from digest.graph.build import build_graph
from digest.models import Lesson, ListedBook
from digest.runner import RunOutcome, run_lesson
from digest.sources import tadoku
from digest.tracing import Tracer
from tests.conftest import (
    FakeClient,
    FakeSpeech,
    add_article,
    tadoku_book_page,
    tadoku_list_item,
)

PDF = b"%PDF-1.7 the book, byte for byte"
MP3 = b"ID3 the narration, byte for byte"
NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)


class Site:
    """tadoku.org with four books to read. A test changes answers to break it."""

    def __init__(self) -> None:
        self.books = [
            tadoku_list_item(30, "<ruby>眠<rt>ねむ</rt></ruby>い町", "3", new=True),
            tadoku_list_item(10, "デカりんご", "1"),
            tadoku_list_item(21, "北海道", "2"),
            tadoku_list_item(22, "図書館", "2"),
        ]
        self.pages = {i: tadoku_book_page(f"b{i}-") for i in (10, 21, 22, 30)}
        self.down: dict[str, int] = {}  # end of a path -> status code
        self.files = {"pdf": PDF, "mp3": MP3}
        self.requested: list[str] = []
        self.agents: set[str] = set()

    def handle(self, request: httpx.Request) -> httpx.Response:
        """Answer a request.

        Args:
            request: The request.

        Returns:
            The list, a book's page or a file.
        """
        path = request.url.path.strip("/")
        name = path.rsplit("/", 1)[1]
        self.requested.append(name)
        self.agents.add(request.headers["User-Agent"])
        for end, code in self.down.items():
            if path.endswith(end):
                return httpx.Response(code)
        if name == "free-books":
            return httpx.Response(200, text="".join(self.books))
        if name.isdigit():
            return httpx.Response(200, text=self.pages[int(name)])
        return httpx.Response(200, content=self.files[name.rsplit(".", 1)[1]])


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[Site]:
    """A fake tadoku.org.

    Args:
        monkeypatch: Pytest monkeypatch.

    Yields:
        The site.
    """
    fake = Site()
    with httpx.Client(transport=httpx.MockTransport(fake.handle)) as client:
        monkeypatch.setattr(tadoku.httpx, "get", client.get)
        monkeypatch.setattr(tadoku.httpx, "stream", client.stream)
        monkeypatch.setattr(tadoku, "PAUSE_SECONDS", 0)
        yield fake


def choose(
    conn: sqlite3.Connection, *, days: float = 0, start_level: int = 2, read: bool = True
) -> str | None:
    """Choose a book some days after NOW.

    Args:
        conn: Database connection.
        days: Days after NOW.
        start_level: Lowest level.
        read: Mark the book as read.

    Returns:
        Its title, or None if there is none.
    """
    chosen = tadoku.choose(
        conn,
        start_level=start_level,
        user_agent="test",
        progress=lambda m: None,
        now=NOW + timedelta(days=days),
    )
    if chosen is None:
        return None
    book, article = chosen
    if read:
        db_articles.finish_part(conn, article.id, parts_done=1, parts_total=1)
    return book.title


@dataclass
class Run:
    outcome: RunOutcome
    nodes: list[str]
    clients: dict[str, FakeClient]
    speech: FakeSpeech


def run_book(
    settings: Settings,
    conn: sqlite3.Connection,
    cp: sqlite3.Connection,
    resume: str | None = None,
) -> Run:
    """Make a Tadoku lesson with models that fail the test when they are asked anything.

    Args:
        settings: Test settings.
        conn: Database connection.
        cp: Checkpoint connection.
        resume: Run id to resume.

    Returns:
        The outcome, the nodes that ran, and the fakes.
    """
    clients = {r: FakeClient("gemini", settings.models[r].model) for r in ("main", "lite")}
    speech = FakeSpeech(settings.audio_dir)
    nodes: list[str] = []
    outcome = run_lesson(
        settings,
        conn,
        source="tadoku",
        lesson_date=date(2026, 12, 20),
        target_level="N3",
        resume_run_id=resume,
        progress=lambda m: None,
        on_node=lambda name, state: nodes.append(name) if state == "started" else None,
        clients=clients,
        tracer=Tracer(),
        speech=speech,
        checkpoint_conn=cp,
    )
    return Run(outcome, nodes, clients, speech)


def status(conn: sqlite3.Connection, book: int) -> str | None:
    """Catalog status of a book.

    Args:
        conn: Database connection.
        book: Number of the book.

    Returns:
        The status, or None if no lesson has got to it.
    """
    item = db_articles.get_catalog_item(conn, f"tadoku:{book}")
    return item.status if item else None


# --- pages --------------------------------------------------------------------------------------


def test_the_list_keeps_books_that_may_be_shown_with_their_level_and_narration() -> None:
    page = "<html>" + "".join(
        [
            tadoku_list_item(1, "<ruby>町<rt>まち</rt></ruby> &amp; 村", "3", new=True),
            tadoku_list_item(2, "北海道", "0", narrated=False),
            tadoku_list_item(3, "入門", "start"),
            tadoku_list_item(4, "別の条件", "2", notice="All rights reserved"),
            tadoku_list_item(5, '<img src="cover.jpg">', "2"),
            tadoku_list_item(6, "新しいレベル", "6"),
        ]
    )
    assert [b.model_dump() for b in tadoku.parse_list(page)] == [
        {"id": 1, "title": "町 & 村", "level": 3, "narrated": True},
        {"id": 2, "title": "北海道", "level": 0, "narrated": False},
    ]


LISTED = ListedBook(id=1, title="町", level=2, narrated=True)


def test_a_book_page_gives_the_credits_and_the_pdf_for_the_screen() -> None:
    page = tadoku_book_page("x", credits=("<ruby>作<rt>さく</rt></ruby>：任", "絵：原 千裕"))
    book = tadoku.parse_book(page, LISTED)
    assert book.credits == "作：任、絵：原 千裕"
    assert book.pdf.endswith("/xe.pdf") and book.audio.endswith("/xa.mp3")


@pytest.mark.parametrize(
    ("page", "reason"),
    [
        (tadoku_book_page("x", notice="All rights reserved"), "notice"),
        (tadoku_book_page("x", credits=()), "credits"),
        (tadoku_book_page("x").replace("電子本", "見本"), "pdf"),
        (tadoku_book_page("x").replace("https://tadoku.org", "https://example.org"), "pdf, audio"),
    ],
)
def test_a_page_without_what_a_lesson_needs_is_refused(page: str, reason: str) -> None:
    with pytest.raises(tadoku.BookUnusable, match=reason):
        tadoku.parse_book(page, LISTED)


# --- choosing -----------------------------------------------------------------------------------


def test_books_come_easiest_first_from_the_start_level(
    conn: sqlite3.Connection, site: Site
) -> None:
    assert [choose(conn) for _ in range(4)] == ["北海道", "図書館", "眠い町", None]
    # The list once, and only the pages of the books that were opened.
    assert site.requested == ["free-books", "21", "22", "30"]
    assert choose(conn, start_level=1) == "デカりんご"


def test_a_book_without_narration_is_not_opened(conn: sqlite3.Connection, site: Site) -> None:
    site.books.insert(0, tadoku_list_item(20, "音声なし", "2", narrated=False))
    assert choose(conn) == "北海道"
    assert "20" not in site.requested and status(conn, 20) is None


def test_the_list_is_read_again_when_it_is_old_or_used_up(
    conn: sqlite3.Connection, site: Site
) -> None:
    def lists() -> int:
        return site.requested.count("free-books")

    choose(conn)
    choose(conn, days=29)
    assert lists() == 1
    site.books.append(tadoku_list_item(23, "新しい本", "2", new=True))
    site.pages[23] = tadoku_book_page("b23-")
    assert [choose(conn, days=31) for _ in range(3)] == ["新しい本", "眠い町", None]
    assert lists() == 2  # books already read stay read
    assert choose(conn, days=31.5) is None and lists() == 2
    assert choose(conn, days=33) is None and lists() == 3


def test_the_stored_list_is_used_while_the_site_cannot_be_read(
    conn: sqlite3.Connection, site: Site
) -> None:
    choose(conn)
    site.down["free-books"] = 503
    assert choose(conn, days=31) == "図書館"
    site.down.clear()
    # A new layout: no books at all, or books that seem to have no narration.
    site.books = ["<html>a new layout</html>"]
    assert choose(conn, days=31, read=False) == "眠い町"
    site.books = [tadoku_list_item(30, "眠い町", "3", narrated=False)]
    assert choose(conn, days=31) == "眠い町"


def test_without_a_list_the_error_says_what_is_wrong(conn: sqlite3.Connection, site: Site) -> None:
    site.down["free-books"] = 503
    with pytest.raises(tadoku.SourceError, match="503"):
        choose(conn)
    site.down.clear()
    site.books = ["<html>a new layout</html>"]
    with pytest.raises(tadoku.SourceError, match="layout may have changed"):
        choose(conn)


def test_a_book_that_cannot_be_used_is_skipped_for_good(
    conn: sqlite3.Connection, site: Site
) -> None:
    site.pages[21] = tadoku_book_page("b21-", notice="All rights reserved")
    site.down["book/22"] = 404
    assert choose(conn) == "眠い町"
    assert (status(conn, 21), status(conn, 22)) == ("failed", "failed")


@pytest.mark.parametrize("gone", [True, False])
def test_an_unusable_last_book_does_not_block_the_source(
    conn: sqlite3.Connection, site: Site, gone: bool
) -> None:
    assert [choose(conn) for _ in range(2)] == ["北海道", "図書館"]
    if gone:
        site.down["book/30"] = 404
    else:
        site.pages[30] = tadoku_book_page("b30-", credits=())
    assert choose(conn) is None and status(conn, 30) == "failed"

    site.books.append(tadoku_list_item(23, "新しい本", "2", new=True))
    site.pages[23] = tadoku_book_page("b23-")
    assert choose(conn, days=2) == "新しい本"  # looked for after a day, not after 30


def test_a_new_page_layout_does_not_use_up_the_books(conn: sqlite3.Connection, site: Site) -> None:
    good = dict(site.pages)
    site.pages = dict.fromkeys(good, "<html>a new layout</html>")
    with pytest.raises(tadoku.SourceError, match="layout of tadoku.org may have changed"):
        choose(conn, start_level=1)
    assert site.requested == ["free-books", "10", "21", "22"]  # 30 is left alone: three at most
    assert [status(conn, book) for book in good] == [None] * 4
    site.pages = good
    assert choose(conn) == "北海道"


def test_requests_are_kept_apart(
    conn: sqlite3.Connection, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr(tadoku, "PAUSE_SECONDS", 2.0)
    monkeypatch.setattr(tadoku, "_last_request", -10.0)
    clock = SimpleNamespace(sleep=waits.append, monotonic=lambda: 0.0)
    monkeypatch.setattr(tadoku, "time", clock)
    choose(conn)
    assert waits == [0.0, 2.0]


# --- lessons ------------------------------------------------------------------------------------


def test_a_book_is_saved_unmodified_and_no_model_or_voice_sees_it(
    settings: Settings, conn: sqlite3.Connection, cp: sqlite3.Connection, site: Site
) -> None:
    run = run_book(settings, conn, cp)

    lesson = run.outcome.result
    assert run.outcome.status == "ready" and lesson == db_lessons.get_lesson(conn, lesson.id)
    assert (settings.data_dir / lesson.book.pdf_path).read_bytes() == PDF
    assert (settings.data_dir / lesson.book.audio_path).read_bytes() == MP3
    assert (lesson.title, lesson.book.level, lesson.target_level) == ("北海道", 2, None)
    assert "作：任" in lesson.attribution and "Shown unmodified" in lesson.attribution
    licence = db_articles.get_article(conn, "tadoku:21").licence
    assert not licence.allow_adapt and not licence.allow_share

    assert run.nodes == ["pick_book", "package"]
    assert run.clients["main"].calls == run.clients["lite"].calls == []
    assert run.speech.spoken == []
    assert conn.execute("SELECT COUNT(*) FROM llm_calls").fetchone()[0] == 0
    # Nothing that a word list or an export could take from the book.
    assert (lesson.text, lesson.source_text, lesson.sentences, lesson.glossary) == ("", "", [], [])
    assert site.agents == {"JPReader-test"}


def test_no_path_in_the_graph_leads_from_a_book_to_the_simplifier(settings: Settings) -> None:
    edges = build_graph(SimpleNamespace(settings=settings)).get_graph().edges
    reached, todo = set(), ["pick_book"]
    while todo:
        node = todo.pop()
        reached.add(node)
        todo += [e.target for e in edges if e.source == node and e.target not in reached]
    assert reached == {"pick_book", "package", "__end__"}
    # The other sources do reach it, so the walk works.
    assert {e.target for e in edges if e.source == START} == {"curator", "pick_book"}
    assert any(e.target == "simplifier" for e in edges)


def test_a_run_says_when_every_book_has_been_read(
    settings: Settings, conn: sqlite3.Connection, cp: sqlite3.Connection, site: Site
) -> None:
    titles = [run_book(settings, conn, cp).outcome.result.title for _ in range(3)]
    assert titles == ["北海道", "図書館", "眠い町"]
    last = run_book(settings, conn, cp).outcome
    assert last.status == "failed" and "No unread Tadoku books from level 2 up" in last.error


def test_a_book_needs_no_key_and_no_word_data(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    cp: sqlite3.Connection,
    site: Site,
) -> None:
    outcome = run_lesson(
        make_settings(API_KEY_PAID=""),
        conn,
        source="tadoku",
        lesson_date=date(2026, 12, 20),
        target_level="N3",
        progress=lambda m: None,
        checkpoint_conn=cp,
    )
    assert outcome.status == "ready"


def test_a_failed_download_can_be_retried_and_keeps_the_book(
    settings: Settings, conn: sqlite3.Connection, cp: sqlite3.Connection, site: Site
) -> None:
    site.down[".mp3"] = 503
    failed = run_book(settings, conn, cp).outcome
    assert (failed.status, failed.resumable) == ("failed", True) and "503" in failed.error
    assert status(conn, 21) == "unused" and db_lessons.get_lesson(conn, failed.run_id) is None

    site.down.clear()
    site.requested.clear()
    resumed = run_book(settings, conn, cp, resume=failed.run_id)
    assert resumed.outcome.status == "ready" and resumed.nodes == ["package"]
    assert site.requested == ["b21-a.mp3"]  # the PDF was kept


def test_a_book_whose_file_is_gone_is_skipped_by_the_next_run(
    settings: Settings, conn: sqlite3.Connection, cp: sqlite3.Connection, site: Site
) -> None:
    site.down["b21-a.mp3"] = 404
    assert run_book(settings, conn, cp).outcome.status == "failed"
    assert status(conn, 21) == "failed"
    assert run_book(settings, conn, cp).outcome.result.title == "図書館"


def test_a_web_page_instead_of_the_file_is_not_kept(
    settings: Settings, conn: sqlite3.Connection, cp: sqlite3.Connection, site: Site
) -> None:
    site.files["pdf"] = b"<html>Maintenance</html>"
    outcome = run_book(settings, conn, cp).outcome
    assert outcome.status == "failed" and "did not send a .pdf" in outcome.error
    assert list((settings.downloads_dir / "tadoku").iterdir()) == []


def test_a_file_asked_for_twice_at_once_is_downloaded_once(
    site: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = site.handle

    def slow(request: httpx.Request) -> httpx.Response:
        time.sleep(0.1)
        return answer(request)

    path = tmp_path / "new" / "a.pdf"
    url = "https://tadoku.org/japanese/wp-content/uploads/a.pdf"
    with httpx.Client(transport=httpx.MockTransport(slow)) as client:
        monkeypatch.setattr(tadoku.httpx, "stream", client.stream)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: tadoku.fetch_file(url, path, "test"), range(2)))
    assert site.requested == ["a.pdf"] and path.read_bytes() == PDF


def test_the_cli_makes_and_resumes_a_book_without_a_key(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    site: Site,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = make_settings(API_KEY_PAID="")
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    site.down[".mp3"] = 503
    failed = CliRunner().invoke(cli.app, ["run", "--source", "tadoku"])
    assert failed.exit_code == 1 and "503" in failed.output

    site.down.clear()
    [run] = conn.execute("SELECT id FROM runs").fetchall()
    # The stored source counts, not the default one, which needs a key.
    resumed = CliRunner().invoke(cli.app, ["run", "--resume", run["id"]])
    assert resumed.exit_code == 0, resumed.output
    assert "北海道  (Tadoku level 2)" in resumed.output and "Shown unmodified" in resumed.output
    for name in ("b21-e.pdf", "b21-a.mp3"):
        assert str(settings.downloads_dir / "tadoku" / name) in resumed.output


def test_a_book_run_resumes_after_the_llm_mode_changed(
    settings: Settings,
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    cp: sqlite3.Connection,
    site: Site,
) -> None:
    site.down[".pdf"] = 503
    failed = run_book(settings, conn, cp).outcome
    site.down.clear()
    resumed = run_book(make_settings(LLM_PROFILE="lite"), conn, cp, resume=failed.run_id).outcome
    assert resumed.status == "ready" and not resumed.result.generated_in_dev_mode


def test_lessons_stored_before_books_still_load(conn: sqlite3.Connection) -> None:
    add_article(conn)
    old = Lesson(
        id="old",
        lesson_date=date(2026, 12, 18),
        article_id="wikinews:1",
        title="t",
        url=None,
        published_on=None,
        part=1,
        parts_total=1,
        target_level="N3",
        estimated_level=None,
        harder_than_requested=False,
        length_off_target=False,
        drafts_used=0,
        chosen_draft=None,
        text="",
        source_text="",
        sentences=[],
        length_ratio=1.0,
        attribution="",
        generated_in_dev_mode=False,
    )
    db_lessons.save_lesson(conn, old)
    conn.execute("UPDATE lessons SET data = json_remove(data, '$.book')")
    assert db_lessons.get_lesson(conn, "old").book is None
