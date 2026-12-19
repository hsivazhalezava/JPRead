"""Settings from config.yaml, overridden by environment variables.

LLM keys are checked only when an LLM is about to be used (`Settings.require_llm`), so
commands such as `digest import` work without any keys.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal, get_args

import yaml
from dotenv import load_dotenv

from digest.grading.levels import LENGTH_BANDS
from digest.models import Exclusion

Provider = Literal["gemini"]
Level = Literal["N4", "N3", "N2", "N1"]  # levels a lesson can have


class Role(StrEnum):
    MAIN = "main"
    LITE = "lite"


class Mode(StrEnum):
    NORMAL = "normal"
    DEV = "dev"  # both roles use the lite model


REPO_ROOT = Path(__file__).resolve().parents[2]

PROVIDER_MODEL_PREFIX: dict[str, str] = {"gemini": "gemini-"}
PROVIDER_KEY_ENV: dict[str, str] = {"gemini": "GEMINI_API_KEY"}


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class ModelTarget:
    provider: Provider
    model: str


@dataclass(frozen=True)
class ModelLimits:
    rpd: int
    rpm: int | None = None


@dataclass(frozen=True)
class Settings:
    mode: Mode
    roles: dict[Role, ModelTarget]  # as configured, before dev mode is applied
    limits: dict[str, ModelLimits]
    max_output_tokens: dict[Role, int]
    max_repairs_per_run: int
    default_level: Level
    stretch_words: int
    hard_words: int
    max_unlisted_share: float
    full_length_chars: int
    part_chars: int
    max_drafts: int
    curator_candidates: int
    glossary_max_unlisted: int
    voicevox_url: str
    voicevox_speaker: int
    wikinews_dump_date: str
    content_exclude: tuple[Exclusion, ...]  # left out of SCP stories, unless changed in the app
    tadoku_start_level: int  # lowest Tadoku level that lessons take, 0 to 5
    user_agent: str
    schedule: bool  # off by default: the server creates today's lesson on start and periodically
    schedule_minutes: int
    auto_download: bool  # the server downloads the Wikinews dump and JMdict if missing
    data_dir: Path
    prompts_dir: Path
    evals_dir: Path  # evaluation cases, baselines and reports, in Git
    eval_prompts_dir: Path | None = None  # prompts for evaluations, if not prompts_dir
    api_keys: dict[str, str] = field(default_factory=dict)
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
        """The JLPT word list, downloaded by hand (data/jlpt/README.md).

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

    @property
    def langfuse_enabled(self) -> bool:
        """Whether tracing is configured.

        Returns:
            True if both Langfuse keys are set.
        """
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    def target(self, role: Role) -> ModelTarget:
        """Model used for a role. In dev mode both roles use the lite model.

        Args:
            role: Role of the caller.

        Returns:
            The provider and model to call.
        """
        if self.mode == Mode.DEV:
            return self.roles[Role.LITE]
        return self.roles[role]

    def limit_for(self, model: str) -> ModelLimits:
        """Request limits configured for a model.

        Args:
            model: Model id.

        Returns:
            The daily and per-minute limits.

        Raises:
            ConfigError: If the model has no configured limit.
        """
        try:
            return self.limits[model]
        except KeyError:
            raise ConfigError(
                f"No daily request limit configured for model {model!r}. "
                f"Add it under llm.limits in config.yaml or to MAX_DAILY_REQUESTS."
            ) from None

    def require_llm(self) -> None:
        """Fail early if a role's model, provider, key or limit is wrong.

        Raises:
            ConfigError: On the first problem found.
        """
        for role in Role:
            t = self.target(role)
            prefix = PROVIDER_MODEL_PREFIX.get(t.provider)
            if prefix is None:
                raise ConfigError(f"Unknown provider {t.provider!r} for role {role}.")
            if not t.model.startswith(prefix):
                raise ConfigError(
                    f"Model {t.model!r} does not belong to provider {t.provider!r} (role {role})."
                )
            if not self.api_keys.get(t.provider):
                raise ConfigError(
                    f"Role {role} uses {t.provider}, but {PROVIDER_KEY_ENV[t.provider]} is not set."
                )
            self.limit_for(t.model)


def _env(name: str, env: dict[str, str]) -> str | None:
    value = env.get(name)
    return value.strip() if value and value.strip() else None


def _model_target(role: Role, llm: dict, env: dict[str, str]) -> ModelTarget:
    cfg = llm.get(role, {})
    upper = role.upper()
    provider = _env(f"LLM_{upper}_PROVIDER", env) or cfg.get("provider", "gemini")
    model = _env(f"LLM_{upper}", env) or cfg.get("model")
    if not model:
        raise ConfigError(f"No model configured for role {role}.")
    return ModelTarget(provider=provider, model=model)


def _mode(llm: dict, env: dict[str, str]) -> Mode:
    mode = _env("LLM_MODE", env) or llm.get("mode", Mode.NORMAL)
    try:
        return Mode(mode)
    except ValueError:
        raise ConfigError(f"LLM_MODE must be 'normal' or 'dev', not {mode!r}.") from None


def _limits(llm: dict, env: dict[str, str]) -> dict[str, ModelLimits]:
    """Limits from config.yaml, with the daily ones replaced by those in MAX_DAILY_REQUESTS."""
    limits = {
        model: ModelLimits(rpd=int(v["rpd"]), rpm=int(v["rpm"]) if v.get("rpm") else None)
        for model, v in (llm.get("limits") or {}).items()
    }
    for model, rpd in _daily_overrides(env).items():
        rpm = limits[model].rpm if model in limits else None
        try:
            limits[model] = ModelLimits(rpd=int(rpd), rpm=rpm)
        except TypeError, ValueError:
            raise ConfigError(
                f"MAX_DAILY_REQUESTS for {model} must be a number, not {rpd!r}."
            ) from None
    return limits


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


def load_settings(
    config_path: Path | None = None,
    env: dict[str, str] | None = None,
    load_env_file: bool = True,
) -> Settings:
    """Read config.yaml and apply environment overrides.

    Args:
        config_path: Config file. Defaults to DIGEST_CONFIG, then the repo's config.yaml.
        env: Environment to read instead of os.environ.
        load_env_file: Load the repo's .env first. Ignored when env is given.

    Returns:
        The settings.

    Raises:
        ConfigError: If a role has no model, or LLM_MODE, MAX_DAILY_REQUESTS,
            lesson.default_level, app.schedule_minutes, content.exclude or
            sources.tadoku.start_level is invalid.
    """
    if load_env_file and env is None:
        load_dotenv(REPO_ROOT / ".env", override=False)
    env = dict(os.environ) if env is None else env

    path = config_path or Path(_env("DIGEST_CONFIG", env) or REPO_ROOT / "config.yaml")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    llm = raw.get("llm", {})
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

    data_dir = Path(_env("DIGEST_DATA_DIR", env) or REPO_ROOT / "data")

    schedule_minutes = int(server.get("schedule_minutes", 60))
    if schedule_minutes < 1:
        raise ConfigError(f"app.schedule_minutes must be at least 1, not {schedule_minutes}.")

    return Settings(
        mode=_mode(llm, env),
        roles={role: _model_target(role, llm, env) for role in Role},
        limits=_limits(llm, env),
        max_output_tokens={
            role: int(llm.get("max_output_tokens", {}).get(role, 8192)) for role in Role
        },
        max_repairs_per_run=int(llm.get("max_repairs_per_run", 2)),
        default_level=default_level,
        stretch_words=int(lesson.get("stretch_words", 10)),
        hard_words=int(lesson.get("hard_words", 3)),
        max_unlisted_share=float(lesson.get("max_unlisted_share", 0.15)),
        full_length_chars=int(lesson.get("full_length_chars", 600)),
        part_chars=int(lesson.get("part_chars", 1200)),
        max_drafts=int(lesson.get("max_drafts", 3)),
        curator_candidates=int(lesson.get("curator_candidates", 8)),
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
        api_keys={p: v for p in PROVIDER_KEY_ENV if (v := _env(PROVIDER_KEY_ENV[p], env))},
        langfuse_public_key=_env("LANGFUSE_PUBLIC_KEY", env),
        langfuse_secret_key=_env("LANGFUSE_SECRET_KEY", env),
        langfuse_base_url=_env("LANGFUSE_BASE_URL", env) or _env("LANGFUSE_HOST", env),
        langfuse_public_url=_env("LANGFUSE_PUBLIC_URL", env),
    )
