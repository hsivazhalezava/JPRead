from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import httpx
import pytest
from typer.testing import CliRunner

from digest import cli, db, db_articles, db_lessons
from digest.config import Profile, Settings
from digest.grading.wordlist import WordList
from digest.models import Lesson, Sentence
from digest.runner import RunOutcome
from digest.sources import scp_jp, wikinews
from digest.speech.voicevox import SpeechUnavailable, Spoken
from tests.conftest import FakeSpeech, add_article
from tests.test_scp_jp import page, write_dataset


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
        (["run", "--source", "wikivoyage"], "is not one of"),
        (["run", "--date", "17-12-2026"], "--date must be a date"),
        (["run", "--resume", "typo"], "No run typo"),
        (["run", "--remake", "typo"], "No lesson typo"),
        (["run", "--remake", "a", "--resume", "b"], "either --remake or --resume"),
        (["run", "--profile", "lite"], "--profile is only for --remake"),
        (["run"], "digest wordlist fetch"),  # JMdict not downloaded yet
        (["import", "wikinews", "--dump-date", "20200101"], "No pinned Wikinews dump"),
    ],
)
def test_user_mistakes_exit_with_2_and_a_message(args: list[str], message: str) -> None:
    result = CliRunner().invoke(cli.app, args)
    assert result.exit_code == 2, result.exception
    assert message in result.stderr


@pytest.mark.parametrize(
    ("source", "module", "function"),
    [("wikinews", wikinews, "ensure_dump"), ("scp", scp_jp, "ensure_dataset")],
)
def test_failed_download_exits_with_1(
    monkeypatch: pytest.MonkeyPatch, source: str, module: ModuleType, function: str
) -> None:
    def offline(*args: object) -> None:
        raise httpx.ConnectError("no network")

    monkeypatch.setattr(module, function, offline)
    result = CliRunner().invoke(cli.app, ["import", source])
    assert result.exit_code == 1 and "no network" in result.stderr


def test_import_scp_stores_the_stories_and_reports_what_was_skipped(
    tmp_path: Path, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_dataset(tmp_path / "data", page(), page(page_name="other", tags=["tale"]))
    monkeypatch.setattr(scp_jp, "ensure_dataset", lambda *args: tmp_path / "data")

    result = CliRunner().invoke(cli.app, ["import", "scp"])

    assert result.exit_code == 0, result.exception
    assert "1 new" in result.stdout and "not_original_japanese" in result.stdout
    assert db_articles.catalog_counts(conn, "scp_jp") == {"unused": 1}


def test_bug_in_a_run_is_not_hidden_as_a_user_mistake(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise KeyError("bug")

    monkeypatch.setattr(WordList, "load", broken)
    assert isinstance(CliRunner().invoke(cli.app, ["run"]).exception, KeyError)


def test_run_uses_the_level_set_in_the_app(
    settings: Settings, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    db.set_setting(conn, "level", "N2")
    levels: list[str] = []

    def fake_run(*args: object, target_level: str, **kwargs: object) -> RunOutcome:
        levels.append(target_level)
        return RunOutcome("r1", "ready", None, None)

    monkeypatch.setattr(cli, "run_lesson", fake_run)
    assert CliRunner().invoke(cli.app, ["run"]).exit_code == 0
    assert CliRunner().invoke(cli.app, ["run", "--level", "N4"]).exit_code == 0
    assert levels == ["N2", "N4"]


@pytest.fixture
def saved_lesson(settings: Settings) -> str:
    """A lesson saved without audio, as after a run with VOICEVOX down.

    Args:
        settings: Test settings.

    Returns:
        Its id.
    """
    with closing(db.connect(settings.db_path)) as conn:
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
        db_lessons.save_lesson(conn, lesson)
    return lesson.id


@pytest.mark.usefixtures("saved_lesson")
def test_forms_command_goes_through_the_saved_lessons() -> None:
    result = CliRunner().invoke(cli.app, ["forms"])
    assert result.exit_code == 0, result.exception
    assert "来た (来る): past" in result.stdout
    assert "駅は静か" not in result.stdout  # nothing to show
    assert "Words with every ending named: 1 of 1" in result.stdout


def test_a_remake_takes_the_level_of_its_lesson_and_can_use_another_profile(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    saved_lesson: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "load_settings", lambda: make_settings(LLM_PROFILE="lite"))
    db.set_setting(conn, "level", "N4")
    runs: list[tuple] = []

    def fake_run(settings: Settings, *args: object, **kwargs: object) -> RunOutcome:
        key = settings.api_key("gemini")
        runs.append((kwargs["remake_lesson_id"], kwargs["target_level"], settings.profile, key))
        return RunOutcome("r1", "ready", None, None)

    monkeypatch.setattr(cli, "run_lesson", fake_run)
    remake = ["run", "--remake", saved_lesson]
    for args in (remake, [*remake, "--level", "N2", "--profile", "main"]):
        assert CliRunner().invoke(cli.app, args).exit_code == 0

    assert runs == [
        (saved_lesson, "N3", "lite", "test-free"),
        (saved_lesson, "N2", "main", "test-paid"),
    ]


def test_a_resumed_remake_uses_the_profile_it_was_started_with(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    saved_lesson: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    active = make_settings(LLM_PROFILE="lite")
    main = active.with_profile(Profile.MAIN)
    for run_id, remake_of in (("remake", saved_lesson), ("normal", None)):
        db.create_run(
            conn,
            run_id=run_id,
            source="wikinews",
            lesson_date="2026-12-17",
            target_level="N2",
            mode="main",
            models=main.run_models(),
            remake_of=remake_of,
        )
    monkeypatch.setattr(cli, "load_settings", lambda: active)
    profiles: list[str] = []

    def fake_run(settings: Settings, *args: object, **kwargs: object) -> RunOutcome:
        profiles.append(settings.profile)
        return RunOutcome("r1", "ready", None, None)

    monkeypatch.setattr(cli, "run_lesson", fake_run)
    for run_id in ("remake", "normal"):  # run_lesson refuses the normal one
        assert CliRunner().invoke(cli.app, ["run", "--resume", run_id]).exit_code == 0
    assert profiles == ["main", "lite"]


@pytest.mark.parametrize(
    ("missing", "message"),
    [("models", "main profile is not set up"), ("key", "API_KEY_PAID is not set")],
)
def test_a_remake_with_a_profile_that_is_not_ready_is_refused_before_it_starts(
    make_settings: Callable[..., Settings],
    conn: sqlite3.Connection,
    saved_lesson: str,
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
    message: str,
) -> None:
    settings = make_settings(LLM_PROFILE="lite", API_KEY_PAID="")
    if missing == "models":
        settings = replace(settings, profiles={Profile.LITE: settings.profiles[Profile.LITE]})
    monkeypatch.setattr(cli, "load_settings", lambda: settings)

    result = CliRunner().invoke(cli.app, ["run", "--remake", saved_lesson, "--profile", "main"])

    assert result.exit_code == 2 and message in result.stderr
    assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0


def test_speech_command_adds_the_missing_audio_in_the_chosen_voice(
    settings: Settings, saved_lesson: str, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    db.set_setting(conn, "speaker", 21)
    engines: list[FakeSpeech] = []

    def build(s: Settings, speaker: int) -> FakeSpeech:
        engines.append(FakeSpeech(settings.audio_dir, speaker=speaker))
        return engines[-1]

    monkeypatch.setattr(cli, "build_speech", build)
    result = CliRunner().invoke(cli.app, ["speech", saved_lesson])
    assert result.exit_code == 0, result.output
    lesson = db_lessons.get_lesson(conn, saved_lesson)
    assert all(s.audio_path for s in lesson.sentences)
    assert lesson.voice_credit == "VOICEVOX:剣崎雌雄"
    [engine] = engines
    assert engine.speaker == 21 and engine.closed


def test_speech_command_with_voicevox_down_exits_1_and_keeps_the_lesson(
    settings: Settings, saved_lesson: str, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli, "build_speech", lambda s, speaker: FakeSpeech(settings.audio_dir, up=False)
    )
    result = CliRunner().invoke(cli.app, ["speech", saved_lesson])
    assert result.exit_code == 1 and "connection refused" in result.output
    lesson = db_lessons.get_lesson(conn, saved_lesson)
    assert lesson.voice_credit is None and not any(s.audio_path for s in lesson.sentences)


def test_speech_command_that_fails_midway_keeps_the_old_voice_and_its_credit(
    settings: Settings, saved_lesson: str, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def use(engine: FakeSpeech) -> None:
        monkeypatch.setattr(cli, "build_speech", lambda s, speaker: engine)

    use(FakeSpeech(settings.audio_dir, speaker=21))
    assert CliRunner().invoke(cli.app, ["speech", saved_lesson]).exit_code == 0
    before = db_lessons.get_lesson(conn, saved_lesson)

    other_voice = FakeSpeech(settings.audio_dir, speaker=3)
    speak = other_voice.speak

    def speak_once(text: str) -> Spoken:
        if other_voice.spoken:
            raise SpeechUnavailable("timed out")
        return speak(text)

    other_voice.speak = speak_once
    use(other_voice)
    result = CliRunner().invoke(cli.app, ["speech", saved_lesson])
    assert other_voice.spoken  # the first sentence worked
    assert result.exit_code == 1 and "The lesson is unchanged" in result.stderr
    assert db_lessons.get_lesson(conn, saved_lesson) == before


def test_speech_command_for_an_unknown_lesson_exits_1() -> None:
    result = CliRunner().invoke(cli.app, ["speech", "nope"])
    assert result.exit_code == 1 and "No lesson nope" in result.stderr
