"""Certified semantic query route (NVIDIA Auto Ontology + fallback)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import OntologyAskRequest, OntologyAskResponse

router = APIRouter(prefix="/ontology", tags=["ontology"])


@router.post("/ask", response_model=OntologyAskResponse)
def ask_certified_ontology(
    req: OntologyAskRequest,
    container: Annotated[AppContainer, Depends(get_container)],
) -> OntologyAskResponse:
    """Answer natural-language ledger/quadrant queries with SQL text and result SHA-256."""
    res = container.ontology_service.ask(req.question)
    return OntologyAskResponse(**res)
