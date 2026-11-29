"""SHA-256 REA ledger inspection, chain verification, and Simulate Tamper routes (ADR-004)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import (
    AuditVerifyRequest,
    AuditVerifyResponse,
    SimulateTamperRequest,
    SimulateTamperResponse,
)

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/events")
def list_rea_events(
    container: Annotated[AppContainer, Depends(get_container)],
    application_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return append-only REA events filtered optionally by application_id."""
    return [ev.to_dict() for ev in container.repo.list_events(application_id=application_id)]


@router.post("/verify-chain", response_model=AuditVerifyResponse)
def verify_audit_chain(
    container: Annotated[AppContainer, Depends(get_container)],
    req: AuditVerifyRequest | None = None,
) -> AuditVerifyResponse:
    """Recompute SHA-256 chain hashes across the live REA ledger and return integrity status."""
    app_id = req.application_id if req is not None else None
    result = container.repo.verify_ledger(application_id=app_id)
    return AuditVerifyResponse(
        valid=result.valid,
        checked_count=result.checked_count,
        corrupted_event_id=result.corrupted_event_id,
        reason=result.reason,
    )


@router.post("/simulate-tamper", response_model=SimulateTamperResponse)
def simulate_tamper(
    container: Annotated[AppContainer, Depends(get_container)],
    req: SimulateTamperRequest | None = None,
) -> SimulateTamperResponse:
    """Clone the ledger in memory, alter one historical field, and verify break detection."""
    target_id = req.target_event_id if req is not None else None
    mutated = req.mutated_field if req is not None else "tampered_discount_override"
    res = container.repo.simulate_tamper(target_event_id=target_id, mutated_field=mutated)
    return SimulateTamperResponse(**res)
