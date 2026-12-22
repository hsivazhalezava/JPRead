"""Langfuse tracing (docs/areas/app.md). Without Langfuse keys every call here is a no-op.

One trace per lesson run, named "daily-lesson", with one span per graph node and one
generation per LLM request. Nodes are given the trace id and root span id explicitly, so
the hierarchy holds even if LangGraph runs a node on another thread.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


class _NullObservation:
    def update(self, **kwargs: Any) -> None:
        pass


@dataclass
class TraceHandle:
    trace_id: str | None
    root_span_id: str | None
    url: str | None


class Tracer:
    def __init__(
        self,
        public_key: str | None = None,
        secret_key: str | None = None,
        base_url: str | None = None,
        public_url: str | None = None,
    ) -> None:
        """Create the tracer. It does nothing without both keys.

        Args:
            public_key: Langfuse public key.
            secret_key: Langfuse secret key.
            base_url: Langfuse address for this process.
            public_url: Langfuse address for the browser, if it differs: inside a container,
                localhost is not the host.
        """
        self._base_url = base_url
        self._public_url = public_url
        self.client = None
        if public_key and secret_key:
            from langfuse import Langfuse

            self.client = Langfuse(public_key=public_key, secret_key=secret_key, base_url=base_url)

    @contextlib.contextmanager
    def run(
        self, *, name: str, run_id: str, tags: list[str], metadata: dict[str, str], input: Any
    ) -> Iterator[TraceHandle]:
        """Open the root span of a lesson run.

        Args:
            name: Trace name.
            run_id: Run id, used as the session id.
            tags: Trace tags.
            metadata: Trace metadata.
            input: Trace input.

        Yields:
            The trace handle. An exception in the block marks the root span as failed.
        """
        if not self.client:
            yield TraceHandle(None, None, None)
            return

        from langfuse import propagate_attributes

        with (
            self.client.start_as_current_observation(
                name=name, as_type="span", input=input
            ) as root,
            propagate_attributes(trace_name=name, session_id=run_id, tags=tags, metadata=metadata),
        ):
            trace_id = self.client.get_current_trace_id()
            handle = TraceHandle(
                trace_id=trace_id,
                root_span_id=self.client.get_current_observation_id(),
                url=self._trace_url(trace_id),
            )
            try:
                yield handle
            except BaseException as e:
                root.update(level="ERROR", status_message=str(e)[:500])
                raise

    def _trace_url(self, trace_id: str | None) -> str | None:
        # The only synchronous API call we make; bad keys or a stopped server must not end the run.
        if not trace_id:
            return None
        try:
            url = self.client.get_trace_url(trace_id=trace_id)
        except Exception as e:
            logger.warning(f"Langfuse is unavailable, continuing without it: {type(e).__name__}")
            return None
        if url and self._base_url and self._public_url:
            return url.replace(self._base_url.rstrip("/"), self._public_url.rstrip("/"), 1)
        return url

    @contextlib.contextmanager
    def span(self, *, name: str, trace: TraceHandle | None, input: Any = None) -> Iterator[Any]:
        """Open a span under the run's root span.

        Args:
            name: Span name.
            trace: Trace to attach to.
            input: Span input.

        Yields:
            The Langfuse span.
        """
        if not self.client:
            yield _NullObservation()
            return

        trace_context = None
        if trace and trace.trace_id:
            trace_context = {"trace_id": trace.trace_id}
            if trace.root_span_id:
                trace_context["parent_span_id"] = trace.root_span_id
        with self.client.start_as_current_observation(
            name=name, as_type="span", input=input, trace_context=trace_context
        ) as span:
            yield span

    @contextlib.contextmanager
    def generation(
        self, *, name: str, model: str, input: Any, metadata: dict[str, Any]
    ) -> Iterator[Any]:
        """Open a generation for one LLM request.

        Args:
            name: Generation name.
            model: Model id.
            input: Prompt sent.
            metadata: Generation metadata.

        Yields:
            The Langfuse generation.
        """
        if not self.client:
            yield _NullObservation()
            return

        with self.client.start_as_current_observation(
            name=name, as_type="generation", model=model, input=input, metadata=metadata
        ) as gen:
            yield gen

    def score(
        self,
        trace: TraceHandle | None,
        name: str,
        value: float,
        comment: str = "",
        score_id: str | None = None,
    ) -> None:
        """Record a score. Does nothing without a trace id.

        Args:
            trace: Trace to score.
            name: Score name.
            value: Score value.
            comment: Optional comment.
            score_id: Id of a score that can change. A new value replaces the old one.
        """
        if self.client and trace and trace.trace_id:
            self.client.create_score(
                trace_id=trace.trace_id,
                name=name,
                value=value,
                comment=comment or None,
                score_id=score_id,
            )

    def flush(self) -> None:
        """Send buffered events."""
        if self.client:
            self.client.flush()
