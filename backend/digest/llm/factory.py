"""All provider differences live here (docs/areas/llm.md).

- Hidden SDK retries are off; every retry goes through `digest.llm.caller` and is counted
  (docs/areas/llm.md D6).
- No sampling parameters are sent (D7).
- Structured output: Gemini `response_schema`. The raw text is validated by our own Pydantic
  call, so invalid output surfaces as `InvalidOutput` with the raw text for one repair attempt.
- Gemini is the only provider (D12). New providers are added here.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Protocol

import pydantic

from digest.config import ModelSpec, Settings, ThinkingLevel
from digest.llm.errors import Fatal, InvalidOutput, LimitWindow, RateLimited, Transient

REQUEST_TIMEOUT_SECONDS = 300

log = logging.getLogger(__name__)


@dataclass
class LLMResult[M: pydantic.BaseModel]:
    raw: str
    parsed: M
    input_tokens: int | None
    output_tokens: int | None  # as billed, so with the thinking tokens


class LLMClient(Protocol):
    provider: str
    model: str

    def generate[M: pydantic.BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[M],
        max_output_tokens: int,
        thinking: ThinkingLevel | None = None,
    ) -> LLMResult[M]:
        """Send one request.

        Args:
            system: System prompt.
            user: User prompt.
            schema: Model the output must match.
            max_output_tokens: Output limit, with the thinking tokens.
            thinking: Thinking level. None for the model's own default.

        Returns:
            The raw and parsed response with token counts.

        Raises:
            LLMError: On any expected provider or output failure.
        """
        ...

    def close(self) -> None:
        """Release the HTTP connections."""
        ...


def _validate[M: pydantic.BaseModel](
    schema: type[M],
    raw: str,
    input_tokens: int | None,
    output_tokens: int | None,
) -> LLMResult[M]:
    try:
        parsed = schema.model_validate_json(raw)
    except pydantic.ValidationError as e:
        raise InvalidOutput(
            f"Output does not match {schema.__name__}: {e}", raw, input_tokens, output_tokens
        ) from None
    return LLMResult(raw, parsed, input_tokens, output_tokens)


# --- Gemini -------------------------------------------------------------------------------------


def _parse_retry_delay(value: Any) -> float | None:
    if isinstance(value, str) and (m := re.fullmatch(r"([\d.]+)s", value.strip())):
        return float(m[1])
    return None


def classify_gemini_429(details: Any) -> tuple[LimitWindow, float | None]:
    """Work out from a 429 body which quota window was exhausted.

    Google APIs report the exhausted quota in a QuotaFailure detail whose quotaId names the
    window (…PerMinute…, …PerDay…). Not yet confirmed against a real Gemini free-tier 429:
    see docs/areas/llm.md D8. Anything unrecognised is "unknown".

    Args:
        details: Error body.

    Returns:
        The window, and the seconds to wait if the body says.
    """
    kind, retry_after = "unknown", None
    error = details.get("error", details) if isinstance(details, dict) else {}
    for d in error.get("details", []) if isinstance(error, dict) else []:
        if not isinstance(d, dict):
            continue
        type_ = str(d.get("@type", ""))
        if type_.endswith("QuotaFailure"):
            for v in d.get("violations", []):
                quota_id = str(v.get("quotaId", "")) + str(v.get("quotaMetric", ""))
                if "PerDay" in quota_id or "per_day" in quota_id.lower():
                    kind = "day"
                elif "PerMinute" in quota_id and kind != "day":
                    kind = "minute"
        elif type_.endswith("RetryInfo"):
            retry_after = _parse_retry_delay(d.get("retryDelay"))
    return kind, retry_after


def _output_tokens(usage: Any) -> int | None:
    """Billed output tokens. Gemini counts thinking tokens apart from those of the answer."""
    answer = getattr(usage, "candidates_token_count", None)
    thoughts = getattr(usage, "thoughts_token_count", None)
    if answer is None and thoughts is None:
        return None
    return (answer or 0) + (thoughts or 0)


class GeminiClient:
    provider = "gemini"

    def __init__(self, model: str, api_key: str, sdk_client: Any | None = None) -> None:
        self.model = model
        if sdk_client is None:
            from google import genai
            from google.genai import types

            sdk_client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    # attempts=1: one try, no SDK retries. Also turns off the async client's
                    # implicit connection-error retry (D6).
                    retry_options=types.HttpRetryOptions(attempts=1),
                    timeout=REQUEST_TIMEOUT_SECONDS * 1000,
                ),
            )
        self._client = sdk_client

    def close(self) -> None:
        """Close the SDK client's HTTP connections."""
        self._client.close()

    def generation_config(
        self,
        *,
        system: str,
        schema: type[pydantic.BaseModel],
        max_output_tokens: int,
        thinking: ThinkingLevel | None = None,
    ) -> Any:
        """Request config. No sampling parameters.

        Args:
            system: System prompt.
            schema: Response schema.
            max_output_tokens: Output limit, with the thinking tokens.
            thinking: Thinking level. None for the model's own default.

        Returns:
            A GenerateContentConfig.
        """
        from google.genai import types

        thinking_config = None
        if thinking:
            level = types.ThinkingLevel(thinking.upper())
            thinking_config = types.ThinkingConfig(thinking_level=level)
        return types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            max_output_tokens=max_output_tokens,
            thinking_config=thinking_config,
        )

    def generate[M: pydantic.BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[M],
        max_output_tokens: int,
        thinking: ThinkingLevel | None = None,
    ) -> LLMResult[M]:
        """Send one request to Gemini and map its errors.

        Args:
            system: System prompt.
            user: User prompt.
            schema: Model the output must match.
            max_output_tokens: Output limit, with the thinking tokens.
            thinking: Thinking level. None for the model's own default.

        Returns:
            The raw and parsed response with token counts.

        Raises:
            RateLimited: On 429.
            Transient: On 408, 5xx, timeouts and transport errors.
            Fatal: On other API errors.
            InvalidOutput: If the response is empty or does not match the schema.
        """
        from google.genai import errors as genai_errors

        config = self.generation_config(
            system=system, schema=schema, max_output_tokens=max_output_tokens, thinking=thinking
        )
        try:
            response = self._client.models.generate_content(
                model=self.model, contents=user, config=config
            )
        except genai_errors.APIError as e:
            code = getattr(e, "code", None)
            body = getattr(e, "details", None)
            detail = json.dumps(body, ensure_ascii=False) if body is not None else str(e)
            if code == 429:
                # Unconfirmed format (D8). Also stored in llm_calls.error.
                log.warning(f"Gemini 429 body: {detail}")
                kind, retry_after = classify_gemini_429(body)
                raise RateLimited(kind, retry_after, detail) from None
            if code is not None and (code >= 500 or code == 408):
                raise Transient(f"Gemini {code}: {detail[:500]}") from None
            raise Fatal(f"Gemini {code}: {detail[:500]}") from None
        except (TimeoutError, ConnectionError) as e:
            raise Transient(f"Gemini connection error: {e}", answered=False) from None
        except Exception as e:  # httpx transport errors and similar
            if type(e).__module__.startswith(("httpx", "httpcore", "aiohttp")):
                raise Transient(f"Gemini transport error: {e}", answered=False) from None
            raise

        raw = response.text or ""
        usage = getattr(response, "usage_metadata", None)
        input_tokens = getattr(usage, "prompt_token_count", None)
        output_tokens = _output_tokens(usage)
        if not raw:
            reason = ""
            if response.candidates:
                reason = str(getattr(response.candidates[0], "finish_reason", ""))
            elif output_tokens is None:
                output_tokens = 0  # a blocked prompt: only the input is counted
            raise InvalidOutput(
                f"Empty response from Gemini (finish reason {reason})",
                raw,
                input_tokens,
                output_tokens,
            )
        return _validate(schema, raw, input_tokens, output_tokens)


# --- factory ------------------------------------------------------------------------------------


def build_client(settings: Settings, spec: ModelSpec) -> LLMClient:
    """Create the client of a model.

    Args:
        settings: Settings.
        spec: The model.

    Returns:
        The client.

    Raises:
        Fatal: If the provider is unknown.
    """
    key = settings.api_keys.get(spec.provider, "")
    if spec.provider == "gemini":
        return GeminiClient(spec.model, key)
    raise Fatal(f"Unknown provider {spec.provider!r}")
