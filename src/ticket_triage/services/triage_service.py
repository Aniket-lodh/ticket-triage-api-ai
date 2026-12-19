from ticket_triage.clients.gemini_embedding_client import GeminiEmbeddingClient
from ticket_triage.clients.gemini_llm_client import GeminiLlmClient
from ticket_triage.config import Settings
from ticket_triage.repositories.policy_repo import PolicyRepository
from ticket_triage.schemas.triage import (
    LLMTriageClassification,
    PolicyCitation,
    TriageResponse,
    TriageTicketRequest,
)
from ticket_triage.services.risk_service import RiskService
from ticket_triage.tickets.retrieval_query import build_ticket_retrieval_query


class TriageService:
    def __init__(
        self,
        settings: Settings,
        policy_repo: PolicyRepository,
        risk_service: RiskService,
        embedding_client: GeminiEmbeddingClient,
        llm_client: GeminiLlmClient,
    ) -> None:
        self._settings = settings
        self._policy_repo = policy_repo
        self._risk_service = risk_service
        self._embedding_client = embedding_client
        self._llm_client = llm_client

    async def triage(self, ticket: TriageTicketRequest) -> TriageResponse:
        query_embedding = await self.embed_ticket_query(ticket)
        matches = await self.retrieve_policy_matches(query_embedding)

        classification = await self._classify_with_llm(ticket, matches)
        citations = await self._resolve_citations(classification, matches)

        needs_review, reasons = self._risk_service.evaluate(
            ticket,
            classification,
            retrieved_chunk_count=len(matches),
        )

        return TriageResponse(
            category=classification.category,
            urgency=classification.urgency,
            draft_reply=classification.draft_reply,
            citations=citations,
            needs_human_review=needs_review,
            review_reasons=reasons,
        )

    async def embed_ticket_query(self, ticket: TriageTicketRequest) -> list[float]:
        query_text = build_ticket_retrieval_query(ticket)
        return await self._embedding_client.embed_retrieval_query(query_text)

    async def retrieve_policy_matches(
        self,
        query_embedding: list[float],
    ) -> list[PolicyCitation]:
        return await self._policy_repo.similarity_search(
            query_embedding,
            top_k=self._settings.policy_top_k,
            similarity_threshold=self._settings.similarity_threshold,
        )

    async def _classify_with_llm(
        self,
        ticket: TriageTicketRequest,
        policy_context: list[PolicyCitation],
    ) -> LLMTriageClassification:
        return await self._llm_client.classify_ticket(ticket, policy_context)

    async def _resolve_citations(
        self,
        classification: LLMTriageClassification,
        fallback_matches: list[PolicyCitation],
    ) -> list[PolicyCitation]:
        if classification.citation_chunk_ids:
            return await self._policy_repo.get_chunks_by_ids(classification.citation_chunk_ids)
        return fallback_matches
