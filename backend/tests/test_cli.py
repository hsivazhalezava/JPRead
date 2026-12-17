from __future__ import annotations

import httpx
import pytest
from typer.testing import CliRunner

from digest import cli
from digest.config import Settings
from digest.grading.wordlist import WordList
from digest.sources import wikinews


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
