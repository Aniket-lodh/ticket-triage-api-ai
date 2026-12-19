from ticket_triage.schemas.triage import TriageTicketRequest


def build_ticket_retrieval_query(ticket: TriageTicketRequest) -> str:
    parts: list[str] = []
    if ticket.channel and ticket.channel.strip():
        parts.append(f"Channel: {ticket.channel.strip()}")
    parts.append(f"Subject: {ticket.subject.strip()}")
    parts.append(ticket.body.strip())
    return "\n\n".join(parts)