"""LangSmith-aware tracing decorator & OpenTelemetry spans/metrics with recursive PII redaction."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache, wraps
from typing import Any, ParamSpec, TypeVar

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from verigreen_guards.output_guard import redact_pii

P = ParamSpec("P")
R = TypeVar("R")


def sanitize_trace_metadata(value: Any) -> Any:
    """Recursively redact any PII strings inside trace inputs, outputs, and metadata."""
    if isinstance(value, str):
        return redact_pii(value)
    if isinstance(value, dict):
        return {k: sanitize_trace_metadata(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_trace_metadata(v) for v in value]
    if isinstance(value, tuple):
        return tuple(sanitize_trace_metadata(v) for v in value)
    return value


@lru_cache(maxsize=1)
def get_otel_handles() -> tuple[trace.Tracer, metrics.Counter, metrics.Counter]:
    """Configure deterministic OpenTelemetry tracer & FinOps/HTTP metric counters."""
    resource = Resource.create({"service.name": "verigreen-api"})
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        trace.set_tracer_provider(TracerProvider(resource=resource))
    if not isinstance(metrics.get_meter_provider(), MeterProvider):
        metrics.set_meter_provider(MeterProvider(resource=resource))

    tracer = trace.get_tracer("verigreen.observability")
    meter = metrics.get_meter("verigreen.observability")
    http_counter = meter.create_counter(
        name="verigreen.http.requests",
        description="Total HTTP requests served by VeriGreen FastAPI edge.",
    )
    decision_counter = meter.create_counter(
        name="verigreen.underwrite.decisions",
        description="Underwriting terminal and pause decisions by outcome.",
    )
    return tracer, http_counter, decision_counter


def trace_underwriting_step(
    name: str,
    run_type: str = "chain",
    tags: tuple[str, ...] = ("verigreen", "rea-underwriting"),
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Wrap callables with OpenTelemetry spans and PII-safe LangSmith @traceable."""
    try:
        from langsmith import traceable  # type: ignore[import-untyped]
    except Exception:
        traceable = None

    def _safe_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
        return dict(sanitize_trace_metadata(inputs))

    def _safe_outputs(outputs: dict[str, Any]) -> dict[str, Any]:
        return dict(sanitize_trace_metadata(outputs))

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        wrapped_target = (
            traceable(
                name=name,
                run_type=run_type,
                tags=list(tags),
                process_inputs=_safe_inputs,
                process_outputs=_safe_outputs,
            )(func)
            if traceable is not None
            else func
        )

        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            tracer, _, _ = get_otel_handles()
            with tracer.start_as_current_span(name, attributes={"verigreen.run_type": run_type}):
                return wrapped_target(*args, **kwargs)

        return wrapper

    return decorator
