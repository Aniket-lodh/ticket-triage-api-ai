from typing import Annotated

from fastapi import APIRouter, Depends, Request

from ticket_triage.schemas.triage import (
    PolicyIngestRequest,
    PolicyIngestResponse,
    TriageResponse,
    TriageTicketRequest,
)
from ticket_triage.services.policy_service import PolicyService
from ticket_triage.services.triage_service import TriageService

router = APIRouter(tags=["triage"])


def get_policy_service(request: Request) -> PolicyService:
    return request.app.state.policy_service


def get_triage_service(request: Request) -> TriageService:
    return request.app.state.triage_service


@router.post("/policies/ingest", response_model=PolicyIngestResponse)
async def ingest_policies(
    payload: PolicyIngestRequest,
    policy_service: Annotated[PolicyService, Depends(get_policy_service)],
) -> PolicyIngestResponse:
    return await policy_service.ingest(payload)


@router.post("/triage", response_model=TriageResponse)
async def triage_ticket(
    payload: TriageTicketRequest,
    triage_service: Annotated[TriageService, Depends(get_triage_service)],
) -> TriageResponse:
    return await triage_service.triage(payload)