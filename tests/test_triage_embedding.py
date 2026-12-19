import json
import math

import httpx
import pytest

from ticket_triage.clients.gemini_embedding_client import GeminiEmbeddingClient
from ticket_triage.clients.gemini_llm_client import GeminiLlmClient
from ticket_triage.config import Settings
from ticket_triage.repositories.policy_repo import PolicyRepository
from ticket_triage.schemas.triage import TriageTicketRequest
from ticket_triage.services.risk_service import RiskService
from ticket_triage.services.triage_service import TriageService
from ticket_triage.tickets.retrieval_query import build_ticket_retrieval_query


class _SessionFactoryStub:
    pass


def test_build_ticket_retrieval_query_includes_channel_subject_and_body() -> None:
    ticket = TriageTicketRequest(
        subject="Duplicate charge",
        body="Please refund invoice INV-1.",
        channel="email",
    )
    query = build_ticket_retrieval_query(ticket)
    assert query == "Channel: email\n\nSubject: Duplicate charge\n\nPlease refund invoice INV-1."


@pytest.mark.asyncio
async def test_embed_ticket_query_returns_gemini_vector() -> None:
    dimensions = 8
    settings = Settings(
        GEMINI_API_KEY="key",
        EMBEDDING_DIMENSIONS=dimensions,
        LLM_MAX_RETRIES=0,
    )
    seen_query: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        text = body["content"]["parts"][0]["text"]
        seen_query["text"] = text
        values = [0.125] * dimensions
        return httpx.Response(200, json={"embedding": {"values": values}})

    ticket = TriageTicketRequest(
        subject="API 500 errors",
        body="Checkout is down.",
        channel="chat",
    )
    expected_query = build_ticket_retrieval_query(ticket)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        embedding_client = GeminiEmbeddingClient(http, settings)
        repo = PolicyRepository(_SessionFactoryStub(), dimensions)  # type: ignore[arg-type]
        llm_client = GeminiLlmClient(http, settings)
        triage_service = TriageService(
            settings, repo, RiskService(settings), embedding_client, llm_client
        )
        vector = await triage_service.embed_ticket_query(ticket)

    assert len(vector) == dimensions
    norm = math.sqrt(sum(value * value for value in vector))
    assert math.isclose(norm, 1.0)
    assert seen_query["text"] == expected_query