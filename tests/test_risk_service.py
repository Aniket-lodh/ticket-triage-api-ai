from ticket_triage.config import Settings
from ticket_triage.schemas.triage import (
    LLMTriageClassification,
    TicketCategory,
    TicketUrgency,
    TriageTicketRequest,
)
from ticket_triage.services.risk_service import RiskService


def test_missing_citations_only_when_retrieval_had_matches() -> None:
    settings = Settings()
    risk = RiskService(settings)
    ticket = TriageTicketRequest(subject="Refund", body="Please refund")
    classification = LLMTriageClassification(
        category=TicketCategory.BILLING,
        urgency=TicketUrgency.MEDIUM,
        draft_reply="OK",
        citation_chunk_ids=[],
    )

    _, reasons_with_matches = risk.evaluate(
        ticket, classification, retrieved_chunk_count=3
    )
    assert "missing_citations" in reasons_with_matches

    _, reasons_without_matches = risk.evaluate(
        ticket, classification, retrieved_chunk_count=0
    )
    assert "missing_citations" not in reasons_without_matches
    assert "no_policy_context" in reasons_without_matches