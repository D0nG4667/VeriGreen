"""Global and Africa 4-Quadrant Green Capital Map route."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import QuadrantsResponse

router = APIRouter(prefix="/quadrants", tags=["quadrants"])


@router.get("", response_model=QuadrantsResponse)
def get_quadrants(
    container: Annotated[AppContainer, Depends(get_container)],
) -> QuadrantsResponse:
    """Return latest sovereign 4-quadrant Gold metrics and country coordinates."""
    return QuadrantsResponse(**container.simulator_service.get_quadrants_snapshot())
