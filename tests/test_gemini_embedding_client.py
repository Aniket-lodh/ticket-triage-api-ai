import json

import httpx
import pytest

from ticket_triage.clients.gemini_embedding_client import (
    GeminiEmbeddingClient,
    GeminiEmbeddingError,
    GeminiEmbeddingTaskType,
)
from ticket_triage.config import Settings


def _settings(*, dimensions: int = 4) -> Settings:
    return Settings(
        GEMINI_API_KEY="test-key",
        EMBEDDING_MODEL="gemini-embedding-001",
        EMBEDDING_DIMENSIONS=dimensions,
        GEMINI_API_BASE="https://generativelanguage.googleapis.com/v1beta",
        LLM_MAX_RETRIES=0,
    )


def _mock_values(dimensions: int) -> list[float]:
    return [float(index) / dimensions for index in range(dimensions)]


@pytest.mark.asyncio
async def test_embed_retrieval_query_calls_embed_content_with_task_type() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(
            200,
            json={"embedding": {"values": _mock_values(4)}},
        )

    settings = _settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = GeminiEmbeddingClient(http, settings)
        vector = await client.embed_retrieval_query("Subject: billing\n\nRefund please.")

    assert len(vector) == 4
    assert captured["body"] == {
        "content": {"parts": [{"text": "Subject: billing\n\nRefund please."}]},
        "taskType": GeminiEmbeddingTaskType.RETRIEVAL_QUERY,
        "outputDimensionality": 4,
    }
    assert "embedContent" in str(captured["url"])
    assert captured["headers"]["x-goog-api-key"] == "test-key"


@pytest.mark.asyncio
async def test_embed_retrieval_documents_uses_retrieval_document_task_type() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"embedding": {"values": _mock_values(4)}})

    settings = _settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = GeminiEmbeddingClient(http, settings)
        vectors = await client.embed_retrieval_documents(["policy chunk text"])

    assert len(vectors) == 1
    assert captured["body"]["taskType"] == GeminiEmbeddingTaskType.RETRIEVAL_DOCUMENT


@pytest.mark.asyncio
async def test_embed_raises_when_api_key_missing() -> None:
    settings = _settings()
    settings = settings.model_copy(update={"gemini_api_key": ""})
    async with httpx.AsyncClient() as http:
        client = GeminiEmbeddingClient(http, settings)
        with pytest.raises(GeminiEmbeddingError, match="GEMINI_API_KEY"):
            await client.embed_retrieval_query("hello")