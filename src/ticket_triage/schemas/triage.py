from enum import StrEnum

from pydantic import BaseModel, Field


class TicketCategory(StrEnum):
    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    SHIPPING = "shipping"
    OTHER = "other"


class TicketUrgency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PolicyIngestStatus(StrEnum):
    NO_MARKDOWN = "no_markdown"
    INDEXED = "indexed"


class PolicyIngestRequest(BaseModel):
    markdown: str | None = None
    source_path: str | None = None
    document_title: str = "support_policy"


class PolicyIngestResponse(BaseModel):
    document_title: str
    chunks_indexed: int
    ingest_status: PolicyIngestStatus


class PolicyCitation(BaseModel):
    chunk_id: str
    document_title: str
    excerpt: str
    similarity_score: float | None = None


class TriageTicketRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1)
    customer_id: str | None = Field(default=None, max_length=128)
    channel: str | None = Field(default="email", max_length=64)


class LLMTriageClassification(BaseModel):
    category: TicketCategory
    urgency: TicketUrgency
    draft_reply: str = Field(min_length=1)
    citation_chunk_ids: list[str] = Field(default_factory=list)


class TriageResponse(BaseModel):
    category: TicketCategory
    urgency: TicketUrgency
    draft_reply: str
    citations: list[PolicyCitation]
    needs_human_review: bool
    review_reasons: list[str] = Field(default_factory=list)