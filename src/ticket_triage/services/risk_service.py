from ticket_triage.config import Settings
from ticket_triage.schemas.triage import (
    LLMTriageClassification,
    TicketCategory,
    TicketUrgency,
    TriageTicketRequest,
)


class RiskService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def evaluate(
        self,
        ticket: TriageTicketRequest,
        classification: LLMTriageClassification,
        retrieved_chunk_count: int,
    ) -> tuple[bool, list[str]]:
        _ = self._settings
        reasons: list[str] = []

        if classification.urgency in (TicketUrgency.HIGH, TicketUrgency.CRITICAL):
            reasons.append("high_urgency")

        if classification.category == TicketCategory.BILLING and "refund" in ticket.body.lower():
            reasons.append("billing_refund_keyword")

        if retrieved_chunk_count == 0:
            reasons.append("no_policy_context")

        if retrieved_chunk_count > 0 and len(classification.citation_chunk_ids) == 0:
            reasons.append("missing_citations")

        needs_review = len(reasons) > 0
        return needs_review, reasons