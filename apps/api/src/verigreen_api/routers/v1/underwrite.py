"""Underwriting routes: POST /underwrite, SSE /underwrite/stream, and HITL /consent."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import ConsentRequest, UnderwriteRequest, UnderwriteResponse

router = APIRouter(prefix="/underwrite", tags=["underwriting"])


def _to_response(raw: dict[str, Any]) -> UnderwriteResponse:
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
    )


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
    return _to_response(raw)


@router.post("/{application_id}/consent", response_model=UnderwriteResponse)
def submit_human_consent(
    application_id: str,
    body: ConsentRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> UnderwriteResponse:
    """Resume paused LangGraph interrupt() after explicit borrower approval or decline."""
    try:
        raw = container.runner.resume_consent(application_id, approved=body.approved)
    except (KeyError, ValueError, PermissionError) as exc:
        raise _map_domain_error(exc) from exc
    return _to_response(raw)


@router.post("/stream")
async def stream_underwriting(
    req: UnderwriteRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> StreamingResponse:
    """Stream real-time LangGraph phase transitions over Server-Sent Events (SSE)."""
    payload = req.model_dump(exclude_none=True)

    async def _event_generator() -> AsyncIterator[str]:
        try:
            async for evt in container.runner.astream_phases(payload):
                event_name = str(evt.get("event", "phase_update"))
                encoded = json.dumps(evt, default=str)
                yield f"event: {event_name}\ndata: {encoded}\n\n"
        except Exception as exc:
            err_payload = json.dumps({"event": "error", "detail": str(exc)}, default=str)
            yield f"event: error\ndata: {err_payload}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
