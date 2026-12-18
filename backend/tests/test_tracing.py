from __future__ import annotations

import threading
from collections.abc import Iterator

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from digest.tracing import TraceHandle, Tracer


def test_run_survives_unreachable_langfuse() -> None:
    tracer = Tracer("pk-lf-test", "sk-lf-test", "http://127.0.0.1:1")

    with tracer.run(name="daily-lesson", run_id="r1", tags=[], metadata={}, input={}) as trace:
        pass

    assert trace.url is None
    tracer.flush()


@pytest.fixture
def exporter() -> InMemorySpanExporter:
    """Collects the finished spans instead of sending them.

    Returns:
        The exporter.
    """
    return InMemorySpanExporter()


@pytest.fixture
def tracer(exporter: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch) -> Iterator[Tracer]:
    """Tracer on the real Langfuse SDK, with its spans going to the exporter.

    Args:
        exporter: Span exporter.
        monkeypatch: Pytest monkeypatch.

    Yields:
        The tracer.
    """
    monkeypatch.setattr(Tracer, "_trace_url", lambda self, trace_id: None)  # asks the server
    t = Tracer()
    t.client = Langfuse(
        public_key="pk-lf-spans",
        secret_key="sk-lf-spans",
        base_url="http://127.0.0.1:1",
        span_exporter=exporter,
        tracer_provider=TracerProvider(),
    )
    yield t
    t.client.shutdown()


def test_node_spans_hang_under_the_run_and_llm_requests_under_their_node(
    tracer: Tracer, exporter: InMemorySpanExporter
) -> None:
    def node(trace: TraceHandle) -> None:
        with (
            tracer.span(name="simplifier", trace=trace),
            tracer.generation(name="simplifier.call", model="m", input="p", metadata={}),
        ):
            pass

    with tracer.run(name="daily-lesson", run_id="r1", tags=[], metadata={}, input={}) as trace:
        # On another thread, where the run's span is not the current one.
        worker = threading.Thread(target=node, args=(trace,))
        worker.start()
        worker.join()
    tracer.flush()

    spans = {s.name: s for s in exporter.get_finished_spans()}
    root, span, request = (spans[n] for n in ("daily-lesson", "simplifier", "simplifier.call"))
    assert root.parent is None
    assert span.parent.span_id == root.context.span_id
    assert request.parent.span_id == span.context.span_id
    assert {s.context.trace_id for s in spans.values()} == {int(trace.trace_id, 16)}


def test_scores_are_attached_to_the_trace(tracer: Tracer, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict] = []
    monkeypatch.setattr(tracer.client, "create_score", lambda **kwargs: sent.append(kwargs))
    tracer.score(TraceHandle("abc", "def", None), "level_pass", 1.0)
    tracer.score(None, "level_pass", 1.0)  # a run that is not traced
    assert [(s["trace_id"], s["name"], s["value"]) for s in sent] == [("abc", "level_pass", 1.0)]


def test_trace_links_use_the_public_address(monkeypatch: pytest.MonkeyPatch) -> None:
    def link(public_url: str | None) -> str | None:
        tracer = Tracer(base_url="http://langfuse.internal:3100/", public_url=public_url)
        tracer.client = client
        return tracer._trace_url("abc")

    client = Langfuse(
        public_key="pk-lf-links",
        secret_key="sk-lf-links",
        base_url="http://127.0.0.1:1",
        tracer_provider=TracerProvider(),
    )
    monkeypatch.setattr(
        client, "get_trace_url", lambda trace_id: f"http://langfuse.internal:3100/traces/{trace_id}"
    )
    assert link("http://localhost:3100") == "http://localhost:3100/traces/abc"
    assert link(None) == "http://langfuse.internal:3100/traces/abc"
    client.shutdown()
