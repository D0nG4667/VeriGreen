"""LangSmith-aware tracing decorator with automatic PII redaction on metadata."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from verigreen_guards.output_guard import redact_pii

P = ParamSpec("P")
R = TypeVar("R")


def sanitize_trace_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Redact any PII strings inside tracing metadata before telemetry export."""
    cleaned: dict[str, Any] = {}
    for key, val in metadata.items():
        cleaned[key] = redact_pii(val) if isinstance(val, str) else val
    return cleaned


def trace_underwriting_step(
    name: str,
    run_type: str = "chain",
    tags: tuple[str, ...] = ("verigreen", "rea-underwriting"),
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Wrap callables with LangSmith @traceable when LANGSMITH_API_KEY is configured."""
    try:
        from langsmith import traceable  # type: ignore[import-untyped]
    except Exception:
        traceable = None

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        wrapped_target = (
            traceable(name=name, run_type=run_type, tags=list(tags))(func)
            if traceable is not None
            else func
        )

        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            return wrapped_target(*args, **kwargs)

        return wrapper

    return decorator
