from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from digest.config import ConfigError, ModelTarget, Settings, load_settings


def test_defaults_use_gemini_for_both_roles(settings: Settings) -> None:
    assert settings.target("main") == ModelTarget("gemini", "gemini-4-hydrogen")
    assert settings.target("lite") == ModelTarget("gemini", "gemini-3.5-flash-lite")
    settings.require_llm()


def test_dev_mode_runs_both_roles_on_lite(make_settings: Callable[..., Settings]) -> None:
    s = make_settings(LLM_MODE="dev")
    assert s.target("main") == s.target("lite") == ModelTarget("gemini", "gemini-3.5-flash-lite")


def test_model_must_belong_to_provider(make_settings: Callable[..., Settings]) -> None:
    s = make_settings(LLM_MAIN="claude-haiku-5-5")  # not a Gemini model
    with pytest.raises(ConfigError, match="does not belong"):
        s.require_llm()


def test_missing_key_is_reported(make_settings: Callable[..., Settings]) -> None:
    s = make_settings(GEMINI_API_KEY="")
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        s.require_llm()


def test_model_without_limit_is_refused(make_settings: Callable[..., Settings]) -> None:
    s = make_settings(LLM_LITE="gemini-9-flash")
    with pytest.raises(ConfigError, match="No daily request limit"):
        s.require_llm()


def test_max_daily_requests_env_overrides_rpd_and_keeps_rpm(
    make_settings: Callable[..., Settings],
) -> None:
    s = make_settings(MAX_DAILY_REQUESTS='{"gemini-4-hydrogen": 3}')
    assert s.limit_for("gemini-4-hydrogen").rpd == 3
    assert s.limit_for("gemini-4-hydrogen").rpm == 5
    assert s.limit_for("gemini-3.5-flash-lite").rpd == 500


@pytest.mark.parametrize("value", ["20", "{", '{"gemini-4-hydrogen": "many"}'])
def test_bad_max_daily_requests(make_settings: Callable[..., Settings], value: str) -> None:
    with pytest.raises(ConfigError):
        make_settings(MAX_DAILY_REQUESTS=value)


def test_loading_settings_leaves_the_environment_alone(
    make_settings: Callable[..., Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LANGFUSE_BASE_URL", raising=False)
    before = dict(os.environ)
    s = make_settings(LANGFUSE_BASE_URL="http://localhost:3100")
    assert s.langfuse_base_url == "http://localhost:3100"
    assert dict(os.environ) == before


@pytest.mark.parametrize("level", ["N5", "n3"])
def test_default_level_must_be_one_a_lesson_can_have(
    make_settings: Callable[..., Settings], tmp_path: Path, level: str
) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        config.read_text().replace("default_level: N3", f"default_level: {level}"), encoding="utf-8"
    )
    with pytest.raises(ConfigError, match=f"one of N4, N3, N2, N1, not '{level}'"):
        make_settings()


def test_schedule_is_off_unless_turned_on(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    assert make_settings().schedule is False
    config = tmp_path / "config.yaml"
    config.write_text(config.read_text() + "app: {schedule: true}\n", encoding="utf-8")
    assert make_settings().schedule is True


def test_schedule_interval_must_be_positive(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(config.read_text() + "app: {schedule_minutes: 0}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="schedule_minutes must be at least 1"):
        make_settings()


@pytest.mark.parametrize("level", ["6", "N3", "'2'"])
def test_tadoku_start_level_is_2_unless_set_to_one_that_exists(
    make_settings: Callable[..., Settings], tmp_path: Path, level: str
) -> None:
    assert make_settings().tadoku_start_level == 2
    config = tmp_path / "config.yaml"
    text = config.read_text()
    config.write_text(text.replace("sources:", "sources:\n  tadoku: {start_level: 3}"))
    assert make_settings().tadoku_start_level == 3
    config.write_text(text.replace("sources:", f"sources:\n  tadoku: {{start_level: {level}}}"))
    with pytest.raises(ConfigError, match="start_level must be 0 to 5"):
        make_settings()


def test_content_exclude_is_checked(settings: Settings, tmp_path: Path) -> None:
    assert settings.content_exclude == ("sexual_content", "graphic_self_harm")
    config = tmp_path / "config.yaml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text + "content: {exclude: [horror]}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="content.exclude"):
        load_settings(config, env={}, load_env_file=False)
