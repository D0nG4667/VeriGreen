"""FastAPI app factory for VeriGreen."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from verigreen_api.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the VeriGreen FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Formally verified inclusive green credit and SDG 12 underwriting API.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "verigreen-api", "version": settings.app_version}

    return application


app = create_app()
