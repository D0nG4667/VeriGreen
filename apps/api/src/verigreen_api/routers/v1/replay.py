"""Zero-Key Judge Replay routes (ADR-006)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import ReplayScenarioSummary, ReplayTraceResponse

router = APIRouter(prefix="/replay", tags=["replay"])


@router.get("", response_model=list[ReplayScenarioSummary])
def list_replays(
    container: Annotated[AppContainer, Depends(get_container)],
) -> list[ReplayScenarioSummary]:
    """List the 4 pre-signed Zero-Key Judge Replay scenarios."""
    return [ReplayScenarioSummary(**item) for item in container.replay_service.list_summaries()]


@router.get("/{replay_id}", response_model=ReplayTraceResponse)
def get_replay_trace(
    replay_id: str,
    container: Annotated[AppContainer, Depends(get_container)],
) -> ReplayTraceResponse:
    """Fetch complete signed phase trace, SHAP drivers, Z3 result, and SHA-256 REA chain."""
    found = container.replay_service.get_replay(replay_id)
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Replay trace '{replay_id}' not found.",
        )
    return ReplayTraceResponse(**found)
