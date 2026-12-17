from __future__ import annotations

from digest.tracing import Tracer


def test_run_survives_unreachable_langfuse() -> None:
    tracer = Tracer("pk-lf-test", "sk-lf-test", "http://127.0.0.1:1")

    with tracer.run(name="daily-lesson", run_id="r1", tags=[], metadata={}, input={}) as trace:
        pass

    assert trace.url is None
    tracer.flush()
