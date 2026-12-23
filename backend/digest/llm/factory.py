"""All provider differences live here (docs/areas/llm.md).

- Hidden SDK retries are off; every retry goes through `digest.llm.caller` and is counted
  (docs/areas/llm.md D6).
- No sampling parameters are sent (D7).
- Structured output: Gemini `response_schema`, or a strict `json_schema` response format. The raw
  text is validated by our own Pydantic call, so invalid output surfaces as `InvalidOutput` with
  the raw text for one repair attempt.
- Providers are Gemini and any API compatible with OpenAI's chat completions (D12). New ones are
  added here.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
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


def parse_output[M: pydantic.BaseModel](
    schema: type[M],
    raw: str,
    input_tokens: int | None,
    output_tokens: int | None,
) -> LLMResult[M]:
    """Read a model's answer as the schema.

    Args:
        schema: Model the output must match.
        raw: The answer.
        input_tokens: Input tokens, if the provider counted them.
        output_tokens: Output tokens, if the provider counted them.

    Returns:
        The raw and parsed answer with token counts.

    Raises:
        InvalidOutput: If the answer does not match the schema.
    """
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
        return parse_output(schema, raw, input_tokens, output_tokens)


# --- OpenAI-compatible --------------------------------------------------------------------------


def _strict_schema(node: Any) -> Any:
    """A JSON schema as strict mode wants it: every property required, no others, no defaults."""
    if isinstance(node, list):
        return [_strict_schema(n) for n in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key in ("properties", "$defs"):  # their keys are names, not keywords
            out[key] = {name: _strict_schema(v) for name, v in value.items()}
        elif key != "default":
            out[key] = _strict_schema(value)
    if "properties" in out:
        out |= {"required": list(out["properties"]), "additionalProperties": False}
    return out


def _answer_text(content: Any) -> str:
    """The answer in a message. With thinking on, it can be a list that has the thoughts too."""
    if isinstance(content, list):
        return "".join(p.get("text") or "" for p in content if p.get("type") == "text")
    return content or ""


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers["retry-after"])
    except KeyError, ValueError:  # it can also be a date
        return None


class CompatibleClient:
    """An API with OpenAI's chat completions, called without an SDK."""

    provider = "openai_compatible"

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,  # the default one does not retry (D6)
        )

    def close(self) -> None:
        """Close the HTTP connections."""
        self._client.close()

    def generate[M: pydantic.BaseModel](
        self,
        *,
        system: str,
        user: str,
        schema: type[M],
        max_output_tokens: int,
        thinking: ThinkingLevel | None = None,
    ) -> LLMResult[M]:
        """Send one request and map its errors.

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
            Transient: On 408, 5xx, timeouts, transport errors and a 200 without a completion.
            Fatal: On other API errors, also when the account has no credit left.
            InvalidOutput: If the response is empty or does not match the schema.
        """
        json_schema = _strict_schema(schema.model_json_schema())
        # The response format only constrains the output. The descriptions of the fields are
        # instructions, so the model has to read the schema too.
        described = (
            f"{system}\n\nAnswer with a JSON object that follows this schema:\n"
            f"{json.dumps(json_schema, ensure_ascii=False)}"
        )
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": described},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_output_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "strict": True, "schema": json_schema},
            },
        }
        if thinking:
            body["reasoning_effort"] = thinking
        try:
            response = self._client.post("chat/completions", json=body)
        except httpx.RequestError as e:
            raise Transient(f"LLM transport error: {e}", answered=False) from None

        code = response.status_code
        if code == 429:
            log.warning(f"LLM 429 body: {response.text}")
            # Which limit it was is not standardised, so the caller retries and then pauses (D8).
            raise RateLimited("unknown", _retry_after(response), response.text)
        if code >= 500 or code == 408:
            raise Transient(f"LLM {code}: {response.text[:500]}")
        if code != 200:
            raise Fatal(f"LLM {code}: {response.text[:500]}")

        try:
            answer = response.json()
            usage = answer.get("usage") or {}
            input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
            choice = answer["choices"][0]
            raw = _answer_text(choice["message"].get("content"))
        except ValueError, LookupError, TypeError, AttributeError:
            # A gateway can answer 200 with a web page, or with an error in the body. It does not
            # say whether the request was billed.
            message = f"LLM answered without a completion: {response.text[:500]}"
            raise Transient(message, answered=False) from None
        if not raw:
            raise InvalidOutput(
                f"Empty response from the LLM (finish reason {choice.get('finish_reason')})",
                raw,
                input_tokens,
                output_tokens,
            )
        return parse_output(schema, raw, input_tokens, output_tokens)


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
    key = settings.api_key(spec.provider) or ""
    if spec.provider == "gemini":
        return GeminiClient(spec.model, key)
    if spec.provider == "openai_compatible":
        return CompatibleClient(spec.model, key, spec.base_url or "")
    raise Fatal(f"Unknown provider {spec.provider!r}")
