from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from digest.config import STEPS, ConfigError, ModelLimits, Settings, load_settings
from tests.conftest import REPO_ROOT


def edit_config(tmp_path: Path, old: str, new: str) -> None:
    """Change the config that make_settings reads.

    Args:
        tmp_path: Temporary directory of the test.
        old: Text to replace, which must be there.
        new: Its replacement.
    """
    config = tmp_path / "config.yaml"
    text = config.read_text(encoding="utf-8")
    assert old in text
    config.write_text(text.replace(old, new), encoding="utf-8")


def test_main_profile_has_a_model_for_each_step(settings: Settings) -> None:
    models = {name: settings.step(name).spec.name for name in STEPS}
    assert models == {
        "curator": "lite",
        "content_check": "lite",
        "simplifier": "main",
        "grammar_check": "lite",
        "fidelity_check": "main",
        "translator": "main",
        "coach": "lite",
    }
    assert settings.step("simplifier").thinking == "medium"
    assert settings.step("translator").thinking is None
    assert settings.run_models()["simplifier"] == "gemini-4-hydrogen"
    assert "coach" not in settings.run_models()
    settings.require_llm()


def test_lite_profile_uses_one_model(make_settings: Callable[..., Settings]) -> None:
    s = make_settings(LLM_PROFILE="lite")
    assert {s.step(name).spec.model for name in STEPS} == {"gemini-3.5-flash-lite"}


def test_the_config_in_the_repo_is_valid(tmp_path: Path) -> None:
    env = {"API_KEY_FREE": "k", "API_KEY_PAID": "k", "DIGEST_DATA_DIR": str(tmp_path)}
    s = load_settings(REPO_ROOT / "config.yaml", env=env, load_env_file=False)
    for profile in s.profiles:
        replace(s, profile=profile).require_llm()


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("simplifier: {model: main,", "simplifier: {model: other,", "'other', which is not in"),
        ("simplifier: {model: main,", "simplify: {model: main,", "unknown step simplify"),
        ("thinking: medium}", "thinking: high}", "'high', but main accepts low, medium"),
        ("thinking: [low, medium]", "thinking: [low, medium, max]", "unknown thinking level max"),
        ("price: {input: 3, output: 15}", "price: {input: 3}", "llm.models.main has no output"),
        ("price: {input: 3, output: 15}", "price: {input: -3, output: 15}", "cannot be negative"),
        ("price: {input: 3, output: 15}", "price: {input: x, output: 15}", "must be numbers"),
        ("monthly_eur: 5, ", "", "llm.budget needs"),
        ("usd_per_eur: 1.25", "usd_per_eur: 0", "must be above 0"),
        ("profile: main", "profile: other", "must be 'main' or 'lite', not 'other'"),
    ],
)
def test_wrong_model_settings_are_refused(
    make_settings: Callable[..., Settings], tmp_path: Path, old: str, new: str, message: str
) -> None:
    edit_config(tmp_path, old, new)
    with pytest.raises(ConfigError, match=message):
        make_settings()


def test_model_must_belong_to_provider(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    edit_config(tmp_path, "model: gemini-4-hydrogen", "model: claude-haiku-5-5")
    with pytest.raises(ConfigError, match="does not belong"):
        make_settings().require_llm()


@pytest.mark.parametrize(
    ("profile", "key", "other"),
    [
        ("lite", "API_KEY_FREE", "API_KEY_PAID"),
        ("main", "API_KEY_PAID", "API_KEY_FREE"),
    ],
)
def test_each_profile_needs_its_own_key(
    make_settings: Callable[..., Settings], profile: str, key: str, other: str
) -> None:
    with pytest.raises(ConfigError, match=f"{key} is not set"):
        make_settings(LLM_PROFILE=profile, **{key: ""}).require_llm()
    make_settings(LLM_PROFILE=profile, **{other: ""}).require_llm()


def test_model_without_limit_is_refused(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    edit_config(tmp_path, "rpd: 500", "")
    with pytest.raises(ConfigError, match="No daily request limit"):
        make_settings().require_llm()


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
        load_settings(config, env={"DIGEST_DATA_DIR": str(tmp_path)}, load_env_file=False)


LOCAL_CONFIG = """
llm:
  models:
    other:
      provider: openai_compatible
      base_url: https://llm.test/v1
      model: other-1
      price: {input: 1, output: 2}
      thinking: [low]
      rpd: 9
  profiles:
    main:
      default: {model: other, thinking: low}
      simplifier: {model: other, thinking: low}
      fidelity_check: {model: other}
      translator: {model: other}
"""


def write_local_config(tmp_path: Path, text: str = LOCAL_CONFIG) -> None:
    """Add the config file that is not in Git, where make_settings looks for it.

    Args:
        tmp_path: Temporary directory of the test.
        text: Its content.
    """
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "config.local.yaml").write_text(text, encoding="utf-8")


def test_local_config_is_merged_over_the_shared_one(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    write_local_config(tmp_path)
    main = make_settings(API_KEY_PAID="", API_KEY_PAID_COMPATIBLE="k")
    main.require_llm()
    assert {main.step(name).spec.model for name in STEPS} == {"other-1"}
    assert main.limit_for("other-1").rpd == 9
    assert main.monthly_eur == 5  # from the shared file, like the models of lite
    lite = make_settings(LLM_PROFILE="lite")
    assert {lite.step(name).spec.model for name in STEPS} == {"gemini-3.5-flash-lite"}


def test_main_has_to_be_set_up_before_it_is_used(tmp_path: Path) -> None:
    env = {"DIGEST_DATA_DIR": str(tmp_path / "data")}
    config = REPO_ROOT / "config.yaml"
    with pytest.raises(ConfigError, match="main profile is not set up"):
        load_settings(config, env={**env, "LLM_PROFILE": "main"}, load_env_file=False)
    write_local_config(tmp_path)
    s = load_settings(config, env={**env, "LLM_PROFILE": "main"}, load_env_file=False)
    assert s.run_models()["translator"] == "other-1"


def test_a_compatible_provider_needs_its_own_key(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    write_local_config(tmp_path)
    with pytest.raises(ConfigError, match="API_KEY_PAID_COMPATIBLE is not set"):
        make_settings().require_llm()


def test_lite_cannot_use_a_provider_that_has_no_free_key(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    write_local_config(tmp_path, LOCAL_CONFIG.replace("    main:\n", "    lite:\n"))
    settings = make_settings(LLM_PROFILE="lite", API_KEY_PAID_COMPATIBLE="k")
    with pytest.raises(ConfigError, match="lite profile cannot use openai_compatible"):
        settings.require_llm()


@pytest.mark.parametrize("url", ["", "base_url: http://llm.test/v1"])
def test_a_compatible_provider_needs_an_https_address(
    make_settings: Callable[..., Settings], tmp_path: Path, url: str
) -> None:
    write_local_config(tmp_path, LOCAL_CONFIG.replace("base_url: https://llm.test/v1", url))
    with pytest.raises(ConfigError, match="needs a base_url"):
        make_settings()


def test_only_main_costs_money(make_settings: Callable[..., Settings]) -> None:
    def price(profile: str) -> float:
        spec = make_settings(LLM_PROFILE=profile).step("curator").spec
        return spec.price.usd(1_000_000, 1_000_000)

    assert price("lite") == 0 < price("main")


def test_lite_can_have_its_own_limits(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    edit_config(tmp_path, "rpd: 20\n", "rpd: 20\n      free: {rpd: 7, rpm: 2}\n")
    model = "gemini-4-hydrogen"
    assert make_settings(LLM_PROFILE="main").limit_for(model) == ModelLimits(20, 5)
    assert make_settings(LLM_PROFILE="lite").limit_for(model) == ModelLimits(7, 2)
    changed = make_settings(LLM_PROFILE="lite", MAX_DAILY_REQUESTS=f'{{"{model}": 3}}')
    assert changed.limit_for(model) == ModelLimits(3, 2)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("simplifier: {model: main,", "simplifier: {model: main, fallback: lite,", "simplifier"),
        ("translator: {model: main}", "grammar_check: {model: main, fallback: lite}", "grammar"),
    ],
)
def test_only_the_grammar_check_of_lite_can_have_a_fallback(
    make_settings: Callable[..., Settings], tmp_path: Path, old: str, new: str, message: str
) -> None:
    edit_config(tmp_path, old, new)
    with pytest.raises(ConfigError, match=f"{message}.* cannot have a fallback"):
        make_settings()
