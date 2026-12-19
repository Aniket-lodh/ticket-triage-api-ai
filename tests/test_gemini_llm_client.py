import json

import httpx
import pytest

from ticket_triage.clients.gemini_llm_client import GeminiLlmClient, GeminiLlmError
from ticket_triage.config import Settings
from ticket_triage.schemas.triage import PolicyCitation, TicketCategory, TriageTicketRequest


def _settings() -> Settings:
    return Settings(
        GEMINI_API_KEY="test-key",
        LLM_MODEL="gemini-2.5-flash",
        GEMINI_API_BASE="https://generativelanguage.googleapis.com/v1beta",
        LLM_MAX_RETRIES=0,
    )


@pytest.mark.asyncio
async def test_classify_ticket_posts_generate_content_with_json_schema() -> None:
    captured: dict[str, object] = {}
    llm_json = {
        "category": "billing",
        "urgency": "high",
        "draft_reply": "We will review your refund request against our billing policy.",
        "citation_chunk_ids": ["support_policy:12", "invalid:id"],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(llm_json)}]}},
                ],
            },
        )

    ticket = TriageTicketRequest(subject="Refund", body="Duplicate charge on invoice.")
    context = [
        PolicyCitation(
            chunk_id="support_policy:12",
            document_title="support_policy",
            excerpt="Refunds within 14 days for monthly plans.",
            similarity_score=0.91,
        ),
    ]

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = GeminiLlmClient(http, _settings())
        result = await client.classify_ticket(ticket, context)

    assert result.category == TicketCategory.BILLING
    assert result.citation_chunk_ids == ["support_policy:12"]
    assert "generateContent" in str(captured["url"])
    body = captured["body"]
    assert isinstance(body, dict)
    generation = body["generationConfig"]
    assert generation["responseMimeType"] == "application/json"
    assert "Refund" in body["contents"][0]["parts"][0]["text"]


@pytest.mark.asyncio
async def test_classify_ticket_raises_when_api_key_missing() -> None:
    settings = _settings().model_copy(update={"gemini_api_key": ""})
    async with httpx.AsyncClient() as http:
        client = GeminiLlmClient(http, settings)
        ticket = TriageTicketRequest(subject="Hi", body="Help")
        with pytest.raises(GeminiLlmError, match="GEMINI_API_KEY"):
            await client.classify_ticket(ticket, [])