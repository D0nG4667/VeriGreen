"""What-If Concessional Policy, Rate Subsidy & SDG 12 Impact Simulator route."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import SimulateRequest, SimulateResponse

router = APIRouter(prefix="/simulate", tags=["simulator"])


@router.post("", response_model=SimulateResponse)
def simulate_policy(
    req: SimulateRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> SimulateResponse:
    """Project MSMEs banked, capital shifted into Underserved Green Alpha, and CO2e avoided."""
    try:
        result = container.simulator_service.run_simulation(
            region=req.region,
            country_iso3=req.country_iso3,
            concessional_pool_usd_millions=req.concessional_pool_usd_millions,
            green_rate_subsidy_bps=req.green_rate_subsidy_bps,
            min_green_score_threshold=req.min_green_score_threshold,
            avg_msme_loan_usd=req.avg_msme_loan_usd,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return SimulateResponse(**result)
