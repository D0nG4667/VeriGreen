"""Certified semantic query routes (NVIDIA Auto Ontology MCP + SSE + SQL fallback)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import (
    OntologyAskRequest,
    OntologyAskResponse,
    OntologyKPIItem,
    OntologyKPIsResponse,
)
from verigreen_observability.logger import get_logger

_LOG = get_logger("verigreen.api.ontology")
router = APIRouter(prefix="/ontology", tags=["ontology"])


@router.get("/kpis", response_model=OntologyKPIsResponse)
def list_certified_kpis(
    container: Annotated[AppContainer, Depends(get_container)],
) -> OntologyKPIsResponse:
    """List the 6 certified SqlAttribute KPIs exported from verigreen_ossie.yaml."""
    items = [OntologyKPIItem(**item) for item in container.ontology_service.list_kpis()]
    return OntologyKPIsResponse(kpis=items)


@router.post("/ask", response_model=OntologyAskResponse)
def ask_certified_ontology(
    req: OntologyAskRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> OntologyAskResponse:
    """Answer natural-language ledger/quadrant queries with SQL text and result SHA-256."""
    res = container.ontology_service.ask(req.question)
    return OntologyAskResponse(**res)


@router.post("/ask/stream")
async def stream_certified_ontology(
    req: OntologyAskRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> StreamingResponse:
    """Stream readiness, answerability, SQL text, and SHA-256 verified rows via SSE."""

    async def _event_generator() -> AsyncIterator[str]:
        try:
            async for evt in container.ontology_service.astream_ask(req.question):
                event_name = str(evt.get("event", "result"))
                encoded = json.dumps(evt.get("data", evt), default=str)
                yield f"event: {event_name}\ndata: {encoded}\n\n"
        except Exception as exc:
            _LOG.warning(f"Ontology SSE stream error: {exc!r}")
            err_payload = json.dumps({"event": "error", "detail": str(exc)}, default=str)
            yield f"event: error\ndata: {err_payload}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
