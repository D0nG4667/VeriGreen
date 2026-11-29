"""Version 1 API router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from verigreen_api.routers.v1.audit import router as audit_router
from verigreen_api.routers.v1.ontology import router as ontology_router
from verigreen_api.routers.v1.quadrants import router as quadrants_router
from verigreen_api.routers.v1.replay import router as replay_router
from verigreen_api.routers.v1.simulate import router as simulate_router
from verigreen_api.routers.v1.status import router as status_router
from verigreen_api.routers.v1.underwrite import router as underwrite_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(underwrite_router)
v1_router.include_router(replay_router)
v1_router.include_router(quadrants_router)
v1_router.include_router(simulate_router)
v1_router.include_router(audit_router)
v1_router.include_router(ontology_router)
v1_router.include_router(status_router)

__all__ = ["v1_router"]
