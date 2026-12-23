from __future__ import annotations

from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from typing import Any, get_args

import httpx
import pytest
from google.genai import errors as genai_errors
from pydantic import BaseModel

from digest.config import STEPS, Settings, ThinkingLevel
from digest.llm.errors import Fatal, InvalidOutput, RateLimited, Transient
from digest.llm.factory import (
    GeminiClient,
    build_client,
    classify_gemini_429,
)

SAMPLING = {"temperature", "top_p", "top_k"}


class Out(BaseModel):
    text: str


def quota_body(quota_id: str, retry_delay: str | None = "17s") -> dict:
    """A 429 body shaped like Google's.

    Args:
        quota_id: Quota id of the violation.
        retry_delay: RetryInfo delay, or None to leave it out.

    Returns:
        The body.
    """
    details = [
        {
            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
            "violations": [
                {"quotaMetric": "generativelanguage.googleapis.com/x", "quotaId": quota_id}
            ],
        }
    ]
    if retry_delay:
        details.append(
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay}
        )
    return {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "quota",
            "details": details,
        }
    }


# --- building clients ---------------------------------------------------------------------------


def test_gemini_clients_have_retries_off(settings: Settings) -> None:
    for spec in settings.models.values():
        with closing(build_client(settings, spec)) as client:
            assert isinstance(client, GeminiClient)
            assert client.model == spec.model
            assert client._client._api_client._http_options.retry_options.attempts == 1


@pytest.mark.parametrize(("profile", "key"), [("lite", "test-free"), ("main", "test-paid")])
def test_clients_use_the_key_of_the_profile(
    make_settings: Callable[..., Settings], profile: str, key: str
) -> None:
    settings = make_settings(LLM_PROFILE=profile)
    for step in STEPS:
        with closing(build_client(settings, settings.step(step).spec)) as client:
            assert client._client._api_client.api_key == key


def test_an_unknown_provider_is_refused(settings: Settings) -> None:
    spec = replace(settings.models["main"], provider="other")
    with pytest.raises(Fatal, match="Unknown provider 'other'"):
        build_client(settings, spec)


@pytest.mark.parametrize("level", get_args(ThinkingLevel))
def test_gemini_request_has_the_thinking_level(level: ThinkingLevel) -> None:
    with closing(GeminiClient("gemini-4-neon", "k")) as client:
        config = client.generation_config(
            system="s", schema=Out, max_output_tokens=100, thinking=level
        )
        default = client.generation_config(system="s", schema=Out, max_output_tokens=100)
    assert config.thinking_config.thinking_level.value == level.upper()
    assert default.thinking_config is None  # the model's own default


def test_gemini_request_has_no_sampling_parameters() -> None:
    with closing(GeminiClient("gemini-4-hydrogen", "k")) as client:
        config = client.generation_config(system="s", schema=Out, max_output_tokens=100)
    for name in SAMPLING:
        assert getattr(config, name) is None
    assert config.response_mime_type == "application/json"


# --- Gemini error mapping -----------------------------------------------------------------------


def test_classify_429_per_day_and_per_minute() -> None:
    assert classify_gemini_429(quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")) == (
        "day",
        17.0,
    )
    assert classify_gemini_429(
        quota_body("GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    ) == (
        "minute",
        17.0,
    )
    assert classify_gemini_429({"error": {"code": 429}}) == ("unknown", None)
    assert classify_gemini_429(None) == ("unknown", None)


class _Models:
    def __init__(self, exc: Exception | None = None, response: object = None) -> None:
        self.exc, self.response = exc, response

    def generate_content(self, **kwargs: Any) -> object:
        if self.exc:
            raise self.exc
        return self.response


class _SDK:
    def __init__(self, **kw: Any) -> None:
        self.models = _Models(**kw)


def gemini_raising(exc: Exception) -> GeminiClient:
    """Gemini client whose SDK raises.

    Args:
        exc: Exception to raise.

    Returns:
        The client.
    """
    return GeminiClient("gemini-4-hydrogen", "k", sdk_client=_SDK(exc=exc))


def test_gemini_daily_429_maps_to_rate_limited_day() -> None:
    body = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    with pytest.raises(RateLimited) as e:
        gemini_raising(genai_errors.ClientError(429, body)).generate(
            system="s", user="u", schema=Out, max_output_tokens=10
        )
    assert e.value.kind == "day"


def test_gemini_5xx_is_transient_and_400_fatal() -> None:
    with pytest.raises(Transient) as e:
        gemini_raising(genai_errors.ServerError(503, {"error": {"code": 503}})).generate(
            system="s", user="u", schema=Out, max_output_tokens=10
        )
    assert e.value.answered
    with pytest.raises(Fatal):
        gemini_raising(genai_errors.ClientError(400, {"error": {"code": 400}})).generate(
            system="s", user="u", schema=Out, max_output_tokens=10
        )


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError("timed out"),
        ConnectionResetError("reset by peer"),
        httpx.ReadTimeout("timed out"),
        httpx.ConnectError("no route to host"),
    ],
    ids=lambda e: type(e).__name__,
)
def test_gemini_timeouts_and_connection_errors_are_transient(error: Exception) -> None:
    with pytest.raises(Transient, match=str(error)) as e:
        gemini_raising(error).generate(system="s", user="u", schema=Out, max_output_tokens=10)
    assert not e.value.answered


def test_gemini_bug_is_not_hidden_as_an_outage() -> None:
    with pytest.raises(KeyError):
        gemini_raising(KeyError("bug")).generate(
            system="s", user="u", schema=Out, max_output_tokens=10
        )


@pytest.mark.parametrize(
    ("candidates", "reason"),
    [([SimpleNamespace(finish_reason="MAX_TOKENS")], "MAX_TOKENS"), ([], "")],
)
def test_gemini_empty_response_is_invalid_output_with_the_reason(
    candidates: list[SimpleNamespace], reason: str
) -> None:
    response = SimpleNamespace(
        text=None,
        candidates=candidates,
        usage_metadata=SimpleNamespace(prompt_token_count=12, candidates_token_count=0),
    )
    client = GeminiClient("gemini-4-hydrogen", "k", sdk_client=_SDK(response=response))
    with pytest.raises(InvalidOutput, match=f"finish reason {reason}\\)") as e:
        client.generate(system="s", user="u", schema=Out, max_output_tokens=10)
    assert e.value.raw == "" and e.value.input_tokens == 12


@pytest.mark.parametrize(
    ("candidates", "output_tokens"),
    [([], 0), ([SimpleNamespace(finish_reason="SAFETY")], None)],
    ids=["blocked prompt", "blocked answer"],
)
def test_gemini_blocked_prompt_has_no_output_tokens(
    candidates: list[SimpleNamespace], output_tokens: int | None
) -> None:
    usage = SimpleNamespace(
        prompt_token_count=12, candidates_token_count=None, thoughts_token_count=None
    )
    response = SimpleNamespace(text=None, candidates=candidates, usage_metadata=usage)
    client = GeminiClient("gemini-4-neon", "k", sdk_client=_SDK(response=response))
    with pytest.raises(InvalidOutput) as e:
        client.generate(system="s", user="u", schema=Out, max_output_tokens=10)
    assert (e.value.input_tokens, e.value.output_tokens) == (12, output_tokens)


def test_gemini_output_tokens_include_the_thinking_tokens() -> None:
    usage = SimpleNamespace(
        prompt_token_count=12, candidates_token_count=3, thoughts_token_count=400
    )
    response = SimpleNamespace(text='{"text": "a"}', candidates=[], usage_metadata=usage)
    client = GeminiClient("gemini-4-neon", "k", sdk_client=_SDK(response=response))
    result = client.generate(system="s", user="u", schema=Out, max_output_tokens=10)
    assert (result.input_tokens, result.output_tokens) == (12, 403)


def test_gemini_invalid_json_is_invalid_output() -> None:
    class Resp:
        text = '{"wrong": 1}'
        usage_metadata = SimpleNamespace(prompt_token_count=12, candidates_token_count=3)
        candidates = []

    client = GeminiClient("gemini-4-hydrogen", "k", sdk_client=_SDK(response=Resp()))
    with pytest.raises(InvalidOutput) as e:
        client.generate(system="s", user="u", schema=Out, max_output_tokens=10)
    assert e.value.raw == '{"wrong": 1}'
    assert (e.value.input_tokens, e.value.output_tokens) == (12, 3)
