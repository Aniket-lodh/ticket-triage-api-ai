import pytest
from pydantic import ValidationError

from ticket_triage.schemas.triage import (
    PolicyCitation,
    TicketCategory,
    TicketUrgency,
    TriageResponse,
    TriageTicketRequest,
)


def test_triage_ticket_request_requires_subject_and_body() -> None:
    ticket = TriageTicketRequest(subject="Hello", body="Details here.")
    assert ticket.channel == "email"

    with pytest.raises(ValidationError):
        TriageTicketRequest(subject="", body="x")


def test_triage_response_round_trip_json() -> None:
    payload = TriageResponse(
        category=TicketCategory.BILLING,
        urgency=TicketUrgency.HIGH,
        draft_reply="We will review your refund request.",
        citations=[
            PolicyCitation(
                chunk_id="support_policy:0",
                document_title="support_policy",
                excerpt="Refunds within 14 days.",
                similarity_score=0.91,
            )
        ],
        needs_human_review=True,
        review_reasons=["billing_refund_keyword", "high_urgency"],
    )
    data = payload.model_dump(mode="json")
    restored = TriageResponse.model_validate(data)
    assert restored.category == TicketCategory.BILLING
    assert restored.needs_human_review is True
    assert len(restored.citations) == 1