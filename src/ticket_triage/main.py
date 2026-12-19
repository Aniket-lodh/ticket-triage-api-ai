from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from ticket_triage.api.exception_handlers import register_exception_handlers
from ticket_triage.api.routes import router as api_router
from ticket_triage.clients.gemini_embedding_client import GeminiEmbeddingClient
from ticket_triage.clients.gemini_llm_client import GeminiLlmClient
from ticket_triage.config import Settings, get_settings
from ticket_triage.db import create_db_engine, create_session_factory
from ticket_triage.repositories.policy_repo import PolicyRepository
from ticket_triage.services.policy_service import PolicyService
from ticket_triage.services.risk_service import RiskService
from ticket_triage.services.triage_service import TriageService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)

    app.state.engine = engine
    app.state.session_factory = session_factory

    policy_repo = PolicyRepository(session_factory, settings.embedding_dimensions)
    http_client = httpx.AsyncClient(timeout=settings.llm_timeout_seconds)
    embedding_client = GeminiEmbeddingClient(http_client, settings)
    llm_client = GeminiLlmClient(http_client, settings)
    app.state.http_client = http_client
    app.state.policy_service = PolicyService(settings, policy_repo, embedding_client)
    risk_service = RiskService(settings)
    app.state.risk_service = risk_service
    app.state.triage_service = TriageService(
        settings, policy_repo, risk_service, embedding_client, llm_client
    )

    yield

    await http_client.aclose()
    await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    app = FastAPI(
        title="Policy-Grounded Ticket Triage API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    register_exception_handlers(app)
    app.include_router(api_router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
