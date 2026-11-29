"""Unit tests for PII-safe LangSmith tracing metadata redaction and OpenTelemetry handles."""

from __future__ import annotations

from verigreen_observability import (
    get_otel_handles,
    sanitize_trace_metadata,
    trace_underwriting_step,
)


def test_recursive_pii_sanitization_and_otel_tracing() -> None:
    dirty = {
        "ocr_text": "Contact ada@example.com or +234 801 234 5678 ID 1234567890",
        "nested": [
            {"email": "chidi@lagos.ng"},
            ("call me +254-700-112233", 42),
        ],
    }
    cleaned = sanitize_trace_metadata(dirty)
    assert "ada@example.com" not in cleaned["ocr_text"]
    assert "chidi@lagos.ng" not in cleaned["nested"][0]["email"]
    assert "+254-700-112233" not in cleaned["nested"][1][0]
    assert cleaned["nested"][1][1] == 42

    tracer, http_counter, decision_counter = get_otel_handles()
    assert tracer is not None
    assert http_counter is not None
    assert decision_counter is not None

    @trace_underwriting_step(name="test_obs_step")
    def _echo(payload: dict[str, str]) -> dict[str, str]:
        return {"ok": payload["val"]}

    assert _echo({"val": "clean"}) == {"ok": "clean"}
