"""FastAPI app factory for VeriGreen with OpenTelemetry instrumentation."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from verigreen_api.config import get_settings
from verigreen_api.routers.v1 import v1_router
from verigreen_observability.logger import get_logger
from verigreen_observability.tracer import get_otel_handles

_LOG = get_logger("verigreen.api")


def create_app() -> FastAPI:
    """Create and configure the VeriGreen FastAPI application."""
    settings = get_settings()
    tracer, http_counter, _ = get_otel_handles()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Formally verified inclusive green credit and SDG 12 underwriting API.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex[:12]}"
        t0 = time.perf_counter()
        with tracer.start_as_current_span(
            f"http.{request.method}.{request.url.path}",
            attributes={"http.method": request.method, "http.target": request.url.path},
        ):
            response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        http_counter.add(
            1,
            {"method": request.method, "path": request.url.path, "status": response.status_code},
        )
        response.headers["X-Request-ID"] = req_id
        _LOG.info(
            f"{request.method} {request.url.path} -> {response.status_code} ({elapsed_ms} ms)",
            extra={"request_id": req_id},
        )
        return response

    @application.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "verigreen-api",
            "status": "ok",
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
        }

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "verigreen-api", "version": settings.app_version}

    application.include_router(v1_router)
    return application


app = create_app()
