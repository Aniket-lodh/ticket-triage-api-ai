import asyncio
import json

import httpx

from ticket_triage.config import Settings
from ticket_triage.schemas.triage import (
    LLMTriageClassification,
    PolicyCitation,
    TicketCategory,
    TicketUrgency,
    TriageTicketRequest,
)
from ticket_triage.tickets.retrieval_query import build_ticket_retrieval_query

_RETRYABLE_STATUS = frozenset[int]({429, 500, 502, 503, 504})


class GeminiLlmError(RuntimeError):
    pass


class GeminiLlmClient:
    def __init__(self, http_client: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http_client
        self._settings = settings

    async def classify_ticket(
        self,
        ticket: TriageTicketRequest,
        policy_context: list[PolicyCitation],
    ) -> LLMTriageClassification:
        self._require_api_key()
        allowed_chunk_ids = {citation.chunk_id for citation in policy_context}
        prompt = _build_triage_prompt(ticket, policy_context)
        data = await self._request_json(
            "POST",
            self._generate_content_url(),
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseSchema": _triage_json_schema(),
                },
            },
        )
        classification = _parse_classification(data)
        if allowed_chunk_ids:
            citation_chunk_ids = [
                chunk_id
                for chunk_id in classification.citation_chunk_ids
                if chunk_id in allowed_chunk_ids
            ]
        else:
            citation_chunk_ids = []
        return classification.model_copy(update={"citation_chunk_ids": citation_chunk_ids})

    def _require_api_key(self) -> None:
        if not self._settings.gemini_api_key.strip():
            raise GeminiLlmError("GEMINI_API_KEY is not set")

    def _model_path(self) -> str:
        model = self._settings.llm_model
        if model.startswith("models/"):
            return model.removeprefix("models/")
        return model

    def _generate_content_url(self) -> str:
        base = self._settings.gemini_api_base.rstrip("/")
        return f"{base}/models/{self._model_path()}:generateContent"

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        json: dict[str, object],
    ) -> dict[str, object]:
        last_error: Exception | None = None
        for attempt in range(self._settings.llm_max_retries + 1):
            try:
                response = await self._http.request(
                    method,
                    url,
                    json=json,
                    headers={"x-goog-api-key": self._settings.gemini_api_key},
                )
                retriable = response.status_code in _RETRYABLE_STATUS
                if retriable and attempt < self._settings.llm_max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                if response.is_error:
                    detail = response.text[:500]
                    raise GeminiLlmError(f"Gemini LLM HTTP {response.status_code}: {detail}")
                body = response.json()
                if not isinstance(body, dict):
                    raise GeminiLlmError("Gemini LLM response was not a JSON object")
                return body
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt < self._settings.llm_max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                raise GeminiLlmError("Gemini LLM request failed") from exc
        raise GeminiLlmError("Gemini LLM request failed") from last_error


def _triage_json_schema() -> dict[str, object]:
    return {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "enum": [member.value for member in TicketCategory],
            },
            "urgency": {
                "type": "string",
                "enum": [member.value for member in TicketUrgency],
            },
            "draft_reply": {"type": "string"},
            "citation_chunk_ids": {
                "type": "array",
                "items": {"type": "string"},
            },
        },
        "required": ["category", "urgency", "draft_reply", "citation_chunk_ids"],
    }


def _build_triage_prompt(
    ticket: TriageTicketRequest,
    policy_context: list[PolicyCitation],
) -> str:
    ticket_block = build_ticket_retrieval_query(ticket)
    if ticket.customer_id:
        ticket_block = f"{ticket_block}\n\nCustomer ID: {ticket.customer_id}"

    policy_lines: list[str] = []
    if policy_context:
        for citation in policy_context:
            score = citation.similarity_score
            score_text = f"{score:.3f}" if score is not None else "n/a"
            policy_lines.append(
                f"[chunk_id={citation.chunk_id} document={citation.document_title} "
                f"similarity={score_text}]\n{citation.excerpt}"
            )
    else:
        policy_lines.append("(no policy excerpts retrieved — use category other if unsure)")

    policies_block = "\n\n---\n\n".join(policy_lines)

    return (
        "You triage customer support tickets for an internal help desk.\n"
        "Use ONLY the policy excerpts below when deciding category, urgency, and reply.\n"
        "Pick citation_chunk_ids from the chunk_id values provided (zero or more).\n"
        "draft_reply: professional, concise first response to the customer; reference policy "
        "when applicable.\n"
        "urgency: critical only for widespread outages, security incidents, or explicit "
        "production-down language per policy.\n\n"
        f"## Ticket\n\n{ticket_block}\n\n"
        f"## Policy excerpts\n\n{policies_block}"
    )


def _parse_classification(data: dict[str, object]) -> LLMTriageClassification:
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiLlmError("Gemini generateContent response missing candidates")

    first = candidates[0]
    if not isinstance(first, dict):
        raise GeminiLlmError("Gemini candidate was not an object")

    content = first.get("content")
    if not isinstance(content, dict):
        raise GeminiLlmError("Gemini candidate missing content")

    parts = content.get("parts")
    if not isinstance(parts, list) or not parts:
        raise GeminiLlmError("Gemini candidate content missing parts")

    part0 = parts[0]
    if not isinstance(part0, dict):
        raise GeminiLlmError("Gemini content part was not an object")

    text = part0.get("text")
    if not isinstance(text, str) or not text.strip():
        raise GeminiLlmError("Gemini content part missing text")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GeminiLlmError("Gemini returned invalid JSON for triage classification") from exc

    if not isinstance(payload, dict):
        raise GeminiLlmError("Gemini triage JSON was not an object")

    return LLMTriageClassification.model_validate(payload)
