"""Underwriting routes: POST /underwrite, SSE /underwrite/stream, and HITL /consent."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse

from verigreen_ai.workflows.switch_simulator import evaluate_green_switch_scenario
from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import (
    BillExtractResponse,
    ConsentRequest,
    OfferTermsDTO,
    ReapplySwitchesRequest,
    Sdg12ImpactDTO,
    SimulateSwitchesRequest,
    SimulateSwitchesResponse,
    UnderwriteRequest,
    UnderwriteResponse,
)
from verigreen_api.services.bill_extractor import extract_ephemeral_bill
from verigreen_api.services.underwriting_enrichment import build_offer_terms, build_sdg12_impact
from verigreen_domain.impact import DEFAULT_UNIT_TARIFF_USD, estimate_sdg12_impact

router = APIRouter(prefix="/underwrite", tags=["underwriting"])


def _to_response(raw: Mapping[str, Any], container: AppContainer) -> UnderwriteResponse:
    offer = build_offer_terms(raw)
    impact = build_sdg12_impact(raw, container.simulator_service.get_ember_factor)
    return UnderwriteResponse(
        application_id=str(raw.get("application_id", "")),
        country_iso3=str(raw.get("country_iso3", "NGA")),
        final_decision=raw.get("final_decision", "REJECTED"),
        skeptic_verdict=raw.get("skeptic_verdict", "PENDING"),
        skeptic_rule_hits=list(raw.get("skeptic_rule_hits") or []),
        skeptic_findings=list(raw.get("skeptic_findings") or []),
        missing_artifacts=list(raw.get("missing_artifacts") or []),
        z3_result=dict(raw.get("z3_result") or {}),
        ml_scoring=dict(raw.get("ml_scoring") or {}),
        ontology_context=dict(raw.get("ontology_context") or {}),
        analysis_memo=str(raw.get("analysis_memo") or ""),
        evidence_call_ids=list(raw.get("evidence_call_ids") or []),
        record_hash=raw.get("record_hash"),
        interrupt_payload=list(raw.get("interrupt_payload") or []),
        phase_trace=list(raw.get("phase_trace") or []),
        offer_terms=OfferTermsDTO(**offer) if offer is not None else None,
        sdg12_impact=Sdg12ImpactDTO(**impact),
    )


def _phase_summary(node_delta: Any) -> dict[str, Any]:
    """Expose only phase/status markers on the stream (never raw application fields)."""
    if not isinstance(node_delta, dict):
        return {"phase_trace": []}
    trace = []
    for step in list(node_delta.get("phase_trace") or []):
        if isinstance(step, dict):
            trace.append(
                {"phase": str(step.get("phase", "")), "status": str(step.get("status", ""))}
            )
    return {"phase_trace": trace}


def _map_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, ValueError):
        msg = str(exc)
        code = (
            status.HTTP_409_CONFLICT
            if ("Duplicate" in msg or "awaiting" in msg)
            else status.HTTP_400_BAD_REQUEST
        )
        return HTTPException(status_code=code, detail=msg)
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("", response_model=UnderwriteResponse)
def run_underwriting(
    req: UnderwriteRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> UnderwriteResponse:
    """Execute Phases 1-5 through LangGraph until terminal rejection or HITL interrupt()."""
    try:
        raw = container.runner.start(req.model_dump(exclude_none=True))
    except (ValueError, PermissionError, KeyError) as exc:
        raise _map_domain_error(exc) from exc
    return _to_response(raw, container)


@router.post("/{application_id}/consent", response_model=UnderwriteResponse)
def submit_human_consent(
    application_id: str,
    body: ConsentRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> UnderwriteResponse:
    """Resume paused LangGraph interrupt() after explicit borrower approval or decline."""
    try:
        raw = container.runner.resume_consent(
            application_id,
            approved=body.approved,
            selected_switch_ids=body.selected_switch_ids,
        )
    except (KeyError, ValueError, PermissionError) as exc:
        raise _map_domain_error(exc) from exc
    return _to_response(raw, container)


@router.post("/{application_id}/reapply-switches", response_model=UnderwriteResponse)
def reapply_application_with_switches(
    application_id: str,
    body: ReapplySwitchesRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> UnderwriteResponse:
    """Re-verify a Skeptic-approved UNSAT application using committed Green Switches."""
    try:
        raw = container.runner.reapply_with_switches(
            application_id,
            selected_switch_ids=body.selected_switch_ids,
        )
    except (KeyError, ValueError, PermissionError) as exc:
        raise _map_domain_error(exc) from exc
    return _to_response(raw, container)


@router.post("/simulate-switches", response_model=SimulateSwitchesResponse)
def simulate_green_switches(
    req: SimulateSwitchesRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> SimulateSwitchesResponse:
    """Recompute ML scores, Z3 covenants, and amortized offer terms for toggled Green Switches."""
    try:
        switched = evaluate_green_switch_scenario(
            country_iso3=req.country_iso3,
            industry_isic=req.industry_isic,
            selected_switch_ids=req.selected_switch_ids,
            requested_loan_usd=req.requested_loan_usd,
            monthly_verified_revenue_usd=req.monthly_verified_revenue_usd,
            existing_monthly_debt_usd=req.existing_monthly_debt_usd,
            energy_spend_usd=req.energy_spend_usd,
            claimed_solar_share_pct=req.claimed_solar_share_pct,
            diesel_receipts_usd=req.diesel_receipts_usd,
            skeptic_survived=req.skeptic_verdict == "SURVIVED",
            repo_root=container.repo_root,
            term_months=req.term_months,
            base_rate_bps=req.base_rate_bps,
            include_shap=False,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    iso3 = str(switched["country_iso3"])
    has_switches = bool(switched["selected_switch_ids"])
    impact = asdict(
        estimate_sdg12_impact(
            country_iso3=iso3,
            monthly_energy_spend_usd=float(switched["adjusted_energy_spend_usd"]),
            claimed_solar_share_pct=float(switched["adjusted_solar_share_pct"]),
            ember_gco2_per_kwh=container.simulator_service.get_ember_factor(iso3),
            unit_tariff_usd=req.unit_tariff_usd or DEFAULT_UNIT_TARIFF_USD,
            monthly_grid_kwh=req.kwh,
            baseline_energy_spend_usd=req.energy_spend_usd if has_switches else None,
            baseline_solar_share_pct=req.claimed_solar_share_pct if has_switches else None,
            baseline_monthly_grid_kwh=req.kwh if has_switches else None,
        )
    )
    offer = switched["offer_terms"]
    return SimulateSwitchesResponse(
        country_iso3=iso3,
        industry_isic=str(switched["industry_isic"]),
        available_switches=list(switched["available_switches"]),
        selected_switch_ids=list(switched["selected_switch_ids"]),
        adjusted_solar_share_pct=float(switched["adjusted_solar_share_pct"]),
        adjusted_energy_spend_usd=float(switched["adjusted_energy_spend_usd"]),
        adjusted_diesel_receipts_usd=float(switched["adjusted_diesel_receipts_usd"]),
        ml_scoring=dict(switched["ml_scoring"]),
        z3_result=dict(switched["z3_result"]),
        offer_terms=OfferTermsDTO(**offer) if offer is not None else None,
        sdg12_impact=Sdg12ImpactDTO(**impact),
        remediation_guidance=list(switched["remediation_guidance"]),
        latency_ms=float(switched["latency_ms"]),
    )


@router.post("/extract-bill", response_model=BillExtractResponse)
async def extract_bill_upload(
    file: Annotated[UploadFile, File(...)],
    country_iso3: Annotated[str, Form()] = "NGA",
) -> BillExtractResponse:
    """Inspect an uploaded utility bill strictly in RAM, screen for tampering, and discard bytes."""
    extracted = await extract_ephemeral_bill(file, country_iso3=country_iso3)
    return BillExtractResponse(**asdict(extracted))


@router.post("/stream")
async def stream_underwriting(
    req: UnderwriteRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> StreamingResponse:
    """Stream LangGraph phase transitions over SSE, ending with the typed UnderwriteResponse."""
    payload = req.model_dump(exclude_none=True)

    async def _event_generator() -> AsyncIterator[str]:
        try:
            async for evt in container.runner.astream_phases(payload):
                event_name = str(evt.get("event", "phase_update"))
                if event_name == "workflow_complete":
                    final = _to_response(dict(evt.get("data") or {}), container)
                    frame: dict[str, Any] = {
                        "event": event_name,
                        "application_id": evt.get("application_id"),
                        "data": final.model_dump(mode="json"),
                    }
                elif event_name == "phase_update":
                    frame = {
                        "event": event_name,
                        "node": evt.get("node"),
                        "application_id": evt.get("application_id"),
                        "data": _phase_summary(evt.get("data")),
                    }
                else:
                    frame = {"event": event_name, "detail": str(evt.get("detail", ""))}
                yield f"event: {event_name}\ndata: {json.dumps(frame, default=str)}\n\n"
        except (ValueError, PermissionError, KeyError) as exc:
            err_payload = json.dumps({"event": "error", "detail": str(exc)}, default=str)
            yield f"event: error\ndata: {err_payload}\n\n"
        except Exception:
            err_payload = json.dumps(
                {"event": "error", "detail": "Underwriting check encountered an internal error."},
                default=str,
            )
            yield f"event: error\ndata: {err_payload}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
