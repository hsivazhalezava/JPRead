"""Settings from config.yaml, overridden by data/config.local.yaml and environment variables.

LLM keys are checked only when an LLM is about to be used (`Settings.require_llm`), so
commands such as `digest import` work without any keys.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import Literal, get_args

import yaml
from dotenv import load_dotenv

from digest.grading.levels import LENGTH_BANDS
from digest.models import Exclusion

Provider = Literal["gemini", "openai_compatible"]
Level = Literal["N4", "N3", "N2", "N1"]  # levels a lesson can have


ThinkingLevel = Literal["minimal", "low", "medium", "high", "xhigh"]


class Profile(StrEnum):
    """Which model does which step. Stored as the mode of runs and LLM calls."""

    MAIN = "main"
    LITE = "lite"  # the free key, and mostly the cheap model


# Steps that call a model, by their node name in llm_calls. The coach is not part of a run.
RUN_STEPS = (
    "curator",
    "content_check",
    "simplifier",
    "grammar_check",
    "fidelity_check",
    "translator",
)
STEPS = (*RUN_STEPS, "coach")
# The only step whose model may change by itself, at the start of a run (D41).
FALLBACK_STEP = (Profile.LITE, "grammar_check")

REPO_ROOT = Path(__file__).resolve().parents[2]

PROVIDER_MODEL_PREFIX: dict[str, str] = {"gemini": "gemini-", "openai_compatible": ""}
# Billing is per Google project, so the free and the paid key are different ones (D41). A provider
# missing from a profile cannot be used there: lite counts its requests as free.
PROVIDER_KEY_ENV: dict[Profile, dict[str, str]] = {
    Profile.LITE: {"gemini": "API_KEY_FREE"},
    Profile.MAIN: {"gemini": "API_KEY_PAID", "openai_compatible": "API_KEY_PAID_COMPATIBLE"},
}


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Price:
    """USD per 1M tokens."""

    input: float
    output: float  # thinking tokens too

    def usd(self, input_tokens: int, output_tokens: int) -> float:
        """Cost of a request.

        Args:
            input_tokens: Prompt tokens.
            output_tokens: Response tokens, with the thinking tokens.

        Returns:
            USD.
        """
        return (input_tokens * self.input + output_tokens * self.output) / 1_000_000


@dataclass(frozen=True)
class ModelSpec:
    name: str  # short name in config.yaml
    provider: Provider
    model: str
    price: Price
    max_output_tokens: int
    thinking_levels: tuple[ThinkingLevel, ...] = ()
    base_url: str | None = None  # only for openai_compatible


@dataclass(frozen=True)
class StepModel:
    spec: ModelSpec
    thinking: ThinkingLevel | None = None  # None: the model's own default
    fallback: ModelSpec | None = None  # for runs that start with too few requests left


@dataclass(frozen=True)
class ModelLimits:
    rpd: int
    rpm: int | None = None


@dataclass(frozen=True)
class Settings:
    profile: Profile
    models: dict[str, ModelSpec]  # by short name
    # Each has a model for all of STEPS. main is missing if no config file sets it up.
    profiles: dict[Profile, dict[str, StepModel]]
    limits: dict[str, ModelLimits]  # by model id
    free_limits: dict[str, ModelLimits]  # used instead in lite, for the models listed here
    monthly_eur: float  # spending limit, unless changed in the app
    usd_per_eur: float
    max_repairs_per_run: int
    default_level: Level
    stretch_words: int
    stretch_grammar: int  # different patterns one level above the target
    hard_words: int
    max_unlisted_share: float
    full_length_chars: int
    part_chars: int
    max_drafts: int
    curator_candidates: int
    curator_story_pool: int  # SCP candidates are sampled from this many of the shortest stories
    glossary_max_unlisted: int
    voicevox_url: str
    voicevox_speaker: int
    wikinews_dump_date: str
    content_exclude: tuple[Exclusion, ...]  # left out of lessons, unless changed in the app
    tadoku_start_level: int  # lowest Tadoku level that lessons take, 0 to 5
    user_agent: str
    schedule: bool  # off by default: the server creates today's lesson on start and periodically
    schedule_minutes: int
    auto_download: bool  # the server downloads the Wikinews dump and JMdict if missing
    data_dir: Path
    prompts_dir: Path
    evals_dir: Path  # evaluation cases, baselines and reports, in Git
    eval_prompts_dir: Path | None = None  # prompts for evaluations, if not prompts_dir
    local_models: frozenset[str] = frozenset()  # model ids that only config.local.yaml has
    api_keys: dict[Profile, dict[str, str]] = field(default_factory=dict)  # by provider
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str | None = None
    langfuse_public_url: str | None = None  # for links, if the browser needs another address

    @property
    def db_path(self) -> Path:
        """Path of the app database.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "digest.sqlite"

    @property
    def checkpoint_path(self) -> Path:
        """Path of the LangGraph checkpoint database.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "checkpoints.sqlite"

    @property
    def downloads_dir(self) -> Path:
        """Directory for downloaded dumps and word lists.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "downloads"

    @property
    def word_list_path(self) -> Path:
        """The JLPT word list, added by hand (data/jlpt/README.md).

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "jlpt" / "jlpt_vocab.csv"

    @property
    def scp_terms_path(self) -> Path:
        """Glossary of SCP terms, in Git.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "scp_terms.yaml"

    @property
    def audio_dir(self) -> Path:
        """Directory for generated audio.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "audio"

    @property
    def eval_results_dir(self) -> Path:
        """Directory for the model outputs of evaluations. Not in Git.

        Returns:
            The path under data_dir.
        """
        return self.data_dir / "evals"

    def eval_reports_dir(self, model: str) -> Path:
        """Directory for the reports, baselines and history of evaluations on a model.

        Args:
            model: Model id.

        Returns:
            evals_dir, which is in Git, or eval_results_dir for a model of config.local.yaml.
        """
        return self.eval_results_dir if model in self.local_models else self.evals_dir

    @property
    def langfuse_enabled(self) -> bool:
        """Whether tracing is configured.

        Returns:
            True if both Langfuse keys are set.
        """
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    def step(self, name: str) -> StepModel:
        """Model used for a step in the current profile.

        Args:
            name: One of STEPS.

        Returns:
            The model and its thinking level. The price is zero in lite, the development
            profile, which is assumed to run on the free tier.
        """
        chosen = self.profiles[self.profile][name]
        if self.profile is Profile.LITE:
            return replace(chosen, spec=replace(chosen.spec, price=Price(0, 0)))
        return chosen

    def run_models(self) -> dict[str, str]:
        """Models that a lesson run uses in the current profile.

        Returns:
            Model id by step.
        """
        return {name: self.step(name).spec.model for name in RUN_STEPS}

    def with_profile(self, profile: Profile) -> Settings:
        """These settings with another profile in use.

        Args:
            profile: The profile.

        Returns:
            The changed settings.

        Raises:
            ConfigError: If the profile has no models.
        """
        if profile not in self.profiles:
            raise ConfigError(
                f"The {profile} profile is not set up. Add it to {self.data_dir}/config.local.yaml."
            )
        return replace(self, profile=profile)

    def with_fallback(self) -> Settings:
        """These settings with the fallback in place of the model it is for.

        Returns:
            The changed settings. Equal to these if no step of the profile has a fallback.
        """
        steps = {
            name: StepModel(s.fallback) if s.fallback else s
            for name, s in self.profiles[self.profile].items()
        }
        return replace(self, profiles={**self.profiles, self.profile: steps})

    def api_key(self, provider: str) -> str | None:
        """Key of a provider for the current profile.

        Args:
            provider: Provider name.

        Returns:
            The key, or None if it is not set. The key of the other profile is never used instead.
        """
        return self.api_keys.get(self.profile, {}).get(provider)

    def limit_for(self, model: str) -> ModelLimits:
        """Request limits configured for a model.

        Args:
            model: Model id.

        Returns:
            The daily and per-minute limits in the current profile.

        Raises:
            ConfigError: If the model has no configured limit.
        """
        if self.profile is Profile.LITE and model in self.free_limits:
            return self.free_limits[model]
        try:
            return self.limits[model]
        except KeyError:
            raise ConfigError(
                f"No daily request limit configured for model {model!r}. "
                f"Set its rpd under llm.models in config.yaml."
            ) from None

    def require_llm(self) -> None:
        """Fail early if a step's model, provider, key or limit is wrong.

        Raises:
            ConfigError: On the first problem found.
        """
        options = (self, self.with_fallback())
        for step, t in ((name, s.step(name).spec) for s in options for name in STEPS):
            prefix = PROVIDER_MODEL_PREFIX.get(t.provider)
            if prefix is None:
                raise ConfigError(f"Unknown provider {t.provider!r} for step {step}.")
            if not t.model.startswith(prefix):
                raise ConfigError(
                    f"Model {t.model!r} does not belong to provider {t.provider!r} (step {step})."
                )
            key_env = PROVIDER_KEY_ENV[self.profile].get(t.provider)
            if key_env is None:
                raise ConfigError(f"The {self.profile} profile cannot use {t.provider} ({step}).")
            if not self.api_key(t.provider):
                raise ConfigError(
                    f"The {self.profile} profile uses {t.provider}, but {key_env} is not set."
                )
            self.limit_for(t.model)


def _env(name: str, env: dict[str, str]) -> str | None:
    value = env.get(name)
    return value.strip() if value and value.strip() else None


def _profile(llm: dict, env: dict[str, str]) -> Profile:
    profile = _env("LLM_PROFILE", env) or llm.get("profile", Profile.LITE)
    try:
        return Profile(profile)
    except ValueError:
        raise ConfigError(f"LLM_PROFILE must be 'main' or 'lite', not {profile!r}.") from None


def _model(name: str, cfg: dict) -> ModelSpec:
    where = f"llm.models.{name}"
    try:
        spec = ModelSpec(
            name=name,
            provider=cfg.get("provider", "gemini"),
            model=cfg["model"],
            price=Price(input=float(cfg["price"]["input"]), output=float(cfg["price"]["output"])),
            max_output_tokens=int(cfg.get("max_output_tokens", 8192)),
            thinking_levels=tuple(cfg.get("thinking", ())),
            base_url=cfg.get("base_url"),
        )
    except KeyError as e:
        raise ConfigError(f"{where} has no {e.args[0]}.") from None
    except TypeError, ValueError:
        raise ConfigError(f"{where}: price and max_output_tokens must be numbers.") from None
    if not (0 <= spec.price.input < math.inf and 0 <= spec.price.output < math.inf):
        raise ConfigError(f"{where}: a price cannot be negative.")
    if unknown := set(spec.thinking_levels) - set(get_args(ThinkingLevel)):
        raise ConfigError(f"{where}: unknown thinking level {', '.join(sorted(unknown))}.")
    if spec.provider == "openai_compatible" and not str(spec.base_url).startswith("https://"):
        raise ConfigError(f"{where}: {spec.provider} needs a base_url that starts with https://.")
    return spec


def _steps(profile: Profile, llm: dict, models: dict[str, ModelSpec]) -> dict[str, StepModel]:
    """The model of every step in a profile."""
    where = f"llm.profiles.{profile}"
    cfg = (llm.get("profiles") or {}).get(profile) or {}
    if "default" not in cfg:
        raise ConfigError(f"{where} has no default model.")
    if unknown := set(cfg) - {"default", *STEPS}:
        raise ConfigError(f"{where}: unknown step {', '.join(sorted(unknown))}.")
    steps = {}
    for step in STEPS:
        chosen = cfg.get(step, cfg["default"])
        name, thinking = chosen.get("model"), chosen.get("thinking")
        if name not in models:
            raise ConfigError(f"{where}: {step} uses {name!r}, which is not in llm.models.")
        levels = models[name].thinking_levels
        if thinking is not None and thinking not in levels:
            raise ConfigError(
                f"{where}: {step} has thinking {thinking!r}, but {name} accepts "
                f"{', '.join(levels) or 'none'}."
            )
        fallback = chosen.get("fallback")
        if fallback is not None and (profile, step) != FALLBACK_STEP:
            raise ConfigError(f"{where}: {step} cannot have a fallback.")
        if fallback is not None and fallback not in models:
            raise ConfigError(f"{where}: {step} uses {fallback!r}, which is not in llm.models.")
        steps[step] = StepModel(models[name], thinking, models[fallback] if fallback else None)
    return steps


def _budget(llm: dict) -> tuple[float, float]:
    """The monthly limit in EUR, and what one EUR is in USD."""
    cfg = llm.get("budget") or {}
    try:
        limit, rate = float(cfg["monthly_eur"]), float(cfg["usd_per_eur"])
    except KeyError, TypeError, ValueError:
        raise ConfigError("llm.budget needs the numbers monthly_eur and usd_per_eur.") from None
    if not (0 <= limit < math.inf and 0 < rate < math.inf):
        raise ConfigError("llm.budget: monthly_eur cannot be negative, usd_per_eur must be above 0")
    return limit, rate


def _model_limits(cfg: dict) -> ModelLimits:
    return ModelLimits(rpd=int(cfg["rpd"]), rpm=int(cfg["rpm"]) if cfg.get("rpm") else None)


def _limits(
    llm: dict, env: dict[str, str]
) -> tuple[dict[str, ModelLimits], dict[str, ModelLimits]]:
    """Limits from llm.models, and those of lite where they differ. MAX_DAILY_REQUESTS replaces
    the daily ones in both."""
    models = (llm.get("models") or {}).values()
    limits = {v["model"]: _model_limits(v) for v in models if "rpd" in v}
    try:
        free = {v["model"]: _model_limits(v["free"]) for v in models if "free" in v}
    except KeyError, TypeError, ValueError:
        raise ConfigError("llm.models: free needs the number rpd, and can have rpm.") from None
    for model, rpd in _daily_overrides(env).items():
        rpm = limits[model].rpm if model in limits else None
        try:
            limits[model] = ModelLimits(rpd=int(rpd), rpm=rpm)
        except TypeError, ValueError:
            raise ConfigError(
                f"MAX_DAILY_REQUESTS for {model} must be a number, not {rpd!r}."
            ) from None
        if model in free:
            free[model] = replace(free[model], rpd=int(rpd))
    return limits, free


def _daily_overrides(env: dict[str, str]) -> dict:
    override = _env("MAX_DAILY_REQUESTS", env)
    if not override:
        return {}
    try:
        parsed = json.loads(override)
    except json.JSONDecodeError as e:
        raise ConfigError(f"MAX_DAILY_REQUESTS is not valid JSON: {e}") from None
    if not isinstance(parsed, dict):
        raise ConfigError("MAX_DAILY_REQUESTS must be a JSON object of model id to number.")
    return parsed


def _read_yaml(path: Path) -> dict:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path.name} must be a mapping.")
    return raw


def _merged(base: dict, local: dict) -> dict:
    """base with the values of local. Mappings are merged, anything else is replaced."""
    out = dict(base)
    for key, value in local.items():
        old = out.get(key)
        both = isinstance(old, dict) and isinstance(value, dict)
        out[key] = _merged(old, value) if both else value
    return out


def _model_ids(raw: dict) -> set[str]:
    models = (raw.get("llm") or {}).get("models") or {}
    return {m["model"] for m in models.values() if "model" in m}


def load_settings(
    config_path: Path | None = None,
    env: dict[str, str] | None = None,
    load_env_file: bool = True,
) -> Settings:
    """Read config.yaml, then apply config.local.yaml of the data directory and the environment.

    Args:
        config_path: Config file. Defaults to DIGEST_CONFIG, then the repo's config.yaml.
        env: Environment to read instead of os.environ.
        load_env_file: Load the repo's .env first. Ignored when env is given.

    Returns:
        The settings.

    Raises:
        ConfigError: If a value under llm, LLM_PROFILE, MAX_DAILY_REQUESTS,
            lesson.default_level, app.schedule_minutes, content.exclude or
            sources.tadoku.start_level is invalid.
    """
    if load_env_file and env is None:
        load_dotenv(REPO_ROOT / ".env", override=False)
    env = dict(os.environ) if env is None else env

    path = config_path or Path(_env("DIGEST_CONFIG", env) or REPO_ROOT / "config.yaml")
    data_dir = Path(_env("DIGEST_DATA_DIR", env) or REPO_ROOT / "data")
    shared = _read_yaml(path)
    local_path = data_dir / "config.local.yaml"
    raw = _merged(shared, _read_yaml(local_path)) if local_path.exists() else shared
    llm = raw.get("llm", {})
    models = {name: _model(name, cfg) for name, cfg in (llm.get("models") or {}).items()}
    profile = _profile(llm, env)
    profiles = {p: _steps(p, llm, models) for p in Profile if p in (llm.get("profiles") or {})}
    if profile not in profiles:
        raise ConfigError(f"The {profile} profile is not set up. Add it to {local_path}.")
    monthly_eur, usd_per_eur = _budget(llm)
    limits, free_limits = _limits(llm, env)
    lesson = raw.get("lesson", {})
    speech = raw.get("speech", {})
    server = raw.get("app", {})

    default_level = lesson.get("default_level", "N3")
    if default_level not in LENGTH_BANDS:
        raise ConfigError(
            f"lesson.default_level must be one of {', '.join(LENGTH_BANDS)}, not {default_level!r}."
        )

    sources = raw.get("sources", {})
    start_level = sources.get("tadoku", {}).get("start_level", 2)
    if start_level not in range(6):
        raise ConfigError(f"sources.tadoku.start_level must be 0 to 5, not {start_level!r}.")

    exclude = raw.get("content", {}).get("exclude", list(get_args(Exclusion)))
    if not isinstance(exclude, list) or not set(exclude) <= set(get_args(Exclusion)):
        raise ConfigError(
            f"content.exclude must be a list of {', '.join(get_args(Exclusion))}, not {exclude!r}."
        )

    schedule_minutes = int(server.get("schedule_minutes", 60))
    if schedule_minutes < 1:
        raise ConfigError(f"app.schedule_minutes must be at least 1, not {schedule_minutes}.")

    return Settings(
        profile=profile,
        models=models,
        profiles=profiles,
        limits=limits,
        free_limits=free_limits,
        monthly_eur=monthly_eur,
        usd_per_eur=usd_per_eur,
        max_repairs_per_run=int(llm.get("max_repairs_per_run", 2)),
        default_level=default_level,
        stretch_words=int(lesson.get("stretch_words", 12)),
        stretch_grammar=int(lesson.get("stretch_grammar", 2)),
        hard_words=int(lesson.get("hard_words", 4)),
        max_unlisted_share=float(lesson.get("max_unlisted_share", 0.12)),
        full_length_chars=int(lesson.get("full_length_chars", 600)),
        part_chars=int(lesson.get("part_chars", 1200)),
        max_drafts=int(lesson.get("max_drafts", 3)),
        curator_candidates=int(lesson.get("curator_candidates", 8)),
        curator_story_pool=int(lesson.get("curator_story_pool", 200)),
        glossary_max_unlisted=int(lesson.get("glossary_max_unlisted", 15)),
        voicevox_url=_env("VOICEVOX_URL", env) or speech.get("url", "http://127.0.0.1:50021"),
        voicevox_speaker=int(speech.get("speaker", 21)),
        wikinews_dump_date=str(sources.get("wikinews", {}).get("dump_date")),
        content_exclude=tuple(exclude),
        tadoku_start_level=start_level,
        user_agent=raw.get("user_agent", "JPReader/0.1"),
        schedule=bool(server.get("schedule", False)),
        schedule_minutes=schedule_minutes,
        auto_download=bool(server.get("auto_download", True)),
        data_dir=data_dir,
        prompts_dir=REPO_ROOT / "prompts",
        evals_dir=REPO_ROOT / "evals",
        eval_prompts_dir=Path(p) if (p := _env("DIGEST_EVAL_PROMPTS_DIR", env)) else None,
        local_models=frozenset(_model_ids(raw) - _model_ids(shared)),
        api_keys={
            profile: {p: v for p, name in names.items() if (v := _env(name, env))}
            for profile, names in PROVIDER_KEY_ENV.items()
        },
        langfuse_public_key=_env("LANGFUSE_PUBLIC_KEY", env),
        langfuse_secret_key=_env("LANGFUSE_SECRET_KEY", env),
        langfuse_base_url=_env("LANGFUSE_BASE_URL", env) or _env("LANGFUSE_HOST", env),
        langfuse_public_url=_env("LANGFUSE_PUBLIC_URL", env),
    )
