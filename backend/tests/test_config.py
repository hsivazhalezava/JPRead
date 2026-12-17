from __future__ import annotations

import os
from collections.abc import Callable

import pytest

from digest.config import ConfigError, ModelTarget, Settings


def test_defaults_use_gemini_for_both_roles(settings: Settings) -> None:
    assert settings.target("main") == ModelTarget("gemini", "gemini-3.8-flash")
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
    s = make_settings(MAX_DAILY_REQUESTS='{"gemini-3.8-flash": 3}')
    assert s.limit_for("gemini-3.8-flash").rpd == 3
    assert s.limit_for("gemini-3.8-flash").rpm == 5
    assert s.limit_for("gemini-3.5-flash-lite").rpd == 500


@pytest.mark.parametrize("value", ["20", "{", '{"gemini-3.8-flash": "many"}'])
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
