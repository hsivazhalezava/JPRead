"""FastAPI application. Run it with `digest serve`."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI

from digest.api.context import AppContext, AppSpeech
from digest.api.jobs import RunManager, Scheduler, Setup
from digest.api.routes import router
from digest.config import ModelSpec, Settings, load_settings
from digest.llm.factory import LLMClient, build_client
from digest.runner import build_speech, build_tracer
from digest.tracing import Tracer


def create_app(
    settings: Settings | None = None,
    *,
    manager: RunManager | None = None,
    setup: Setup | None = None,
    today: Callable[[], date] = date.today,
    speech: Callable[[int], AppSpeech] | None = None,
    client: Callable[[ModelSpec], LLMClient] | None = None,
    tracer: Tracer | None = None,
    background: bool = True,
) -> FastAPI:
    """Build the app. The arguments after settings replace real dependencies in tests.

    Args:
        settings: Settings. Loaded from config.yaml and the environment when not given.
        manager: Run manager.
        setup: Setup check.
        today: Today's lesson date.
        speech: Creates a speech engine for a VOICEVOX style id.
        client: Creates the LLM client of a model, for the coach.
        tracer: Tracer of the coach and the ratings.
        background: Start the setup downloads, and the schedule if it is on, with the app.

    Returns:
        The app.
    """
    settings = settings or load_settings()
    manager = manager or RunManager(settings)
    setup = setup or Setup(settings)
    ctx = AppContext(
        settings=settings,
        manager=manager,
        setup=setup,
        scheduler=Scheduler(settings, manager, setup, today=today),
        today=today,
        speech=speech or (lambda speaker: build_speech(settings, speaker)),
        client=client or (lambda spec: build_client(settings, spec)),
        tracer=tracer or build_tracer(settings),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if background:
            ctx.scheduler.start()
        yield
        ctx.manager.end_streams()
        ctx.scheduler.stop()

    app = FastAPI(title="Japanese Daily Digest", lifespan=lifespan)
    app.state.ctx = ctx
    app.include_router(router, prefix="/api")
    return app
