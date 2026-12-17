from __future__ import annotations

import httpx
import pytest
from typer.testing import CliRunner

from digest import cli, db
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.models import Lesson, Sentence
from digest.sources import wikinews
from tests.conftest import FakeSpeech, add_article


@pytest.fixture(autouse=True)
def test_settings(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every command use the test settings instead of config.yaml and .env.

    Args:
        settings: Test settings.
        monkeypatch: Pytest monkeypatch.
    """
    monkeypatch.setattr(cli, "load_settings", lambda: settings)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["run", "--level", "N5"], "Level N5 is not supported"),
        (["run", "--date", "17-12-2026"], "--date must be a date"),
        (["run", "--resume", "typo"], "No run typo"),
        (["run"], "digest wordlist fetch"),  # JMdict not downloaded yet
        (["import", "wikinews", "--dump-date", "20200101"], "No pinned Wikinews dump"),
    ],
)
def test_user_mistakes_exit_with_2_and_a_message(args: list[str], message: str) -> None:
    result = CliRunner().invoke(cli.app, args)
    assert result.exit_code == 2, result.exception
    assert message in result.stderr


def test_failed_download_exits_with_1(monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(*args: object) -> None:
        raise httpx.ConnectError("no network")

    monkeypatch.setattr(wikinews, "ensure_dump", offline)
    result = CliRunner().invoke(cli.app, ["import", "wikinews"])
    assert result.exit_code == 1 and "no network" in result.stderr


def test_bug_in_a_run_is_not_hidden_as_a_user_mistake(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise KeyError("bug")

    monkeypatch.setattr(WordList, "load", broken)
    assert isinstance(CliRunner().invoke(cli.app, ["run"]).exception, KeyError)


class ClosingSpeech(FakeSpeech):
    """FakeSpeech that can be used like the real client, as a context manager."""

    closed: bool = False

    def __enter__(self) -> ClosingSpeech:
        return self

    def __exit__(self, *exc: object) -> None:
        self.closed = True


@pytest.fixture
def saved_lesson(settings: Settings) -> str:
    """A lesson saved without audio, as after a run with VOICEVOX down.

    Args:
        settings: Test settings.

    Returns:
        Its id.
    """
    conn = db.connect(settings.db_path)
    article = add_article(conn)
    lesson = Lesson(
        id="run1",
        lesson_date="2026-12-17",
        article_id=article.id,
        title=article.title,
        url=article.url,
        published_on=article.published_on,
        part=1,
        parts_total=1,
        target_level="N3",
        estimated_level="N3",
        harder_than_requested=False,
        length_off_target=False,
        drafts_used=1,
        chosen_draft=1,
        text="電車が来た。駅は静か。",
        source_text=article.text,
        sentences=[Sentence(index=1, ja="電車が来た。"), Sentence(index=2, ja="駅は静か。")],
        length_ratio=0.8,
        attribution="test",
        generated_in_dev_mode=False,
    )
    db.save_lesson(conn, lesson)
    conn.close()
    return lesson.id


def test_speech_command_adds_the_missing_audio(
    settings: Settings, saved_lesson: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = ClosingSpeech(settings.audio_dir)
    monkeypatch.setattr(cli, "build_speech", lambda s: engine)
    result = CliRunner().invoke(cli.app, ["speech", saved_lesson])
    assert result.exit_code == 0, result.output
    lesson = db.get_lesson(db.connect(settings.db_path), saved_lesson)
    assert all(s.audio_path for s in lesson.sentences)
    assert lesson.voice_credit == "VOICEVOX:ずんだもん"
    assert engine.closed


def test_speech_command_with_voicevox_down_exits_1_and_keeps_the_lesson(
    settings: Settings, saved_lesson: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "build_speech", lambda s: ClosingSpeech(settings.audio_dir, up=False))
    result = CliRunner().invoke(cli.app, ["speech", saved_lesson])
    assert result.exit_code == 1 and "connection refused" in result.output
    lesson = db.get_lesson(db.connect(settings.db_path), saved_lesson)
    assert lesson.voice_credit is None and not any(s.audio_path for s in lesson.sentences)


def test_speech_command_for_an_unknown_lesson_exits_1() -> None:
    result = CliRunner().invoke(cli.app, ["speech", "nope"])
    assert result.exit_code == 1 and "No lesson nope" in result.stderr
