"""Fast HTTP contract and OpenAPI schema tests (mocked AI, millisecond runtime)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from verigreen_api.main import app


def test_health_endpoint_contract() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "verigreen-api", "version": "0.1.0"}


def test_openapi_schema_generated() -> None:
    client = TestClient(app)
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    body = resp.json()
    assert body["info"]["title"] == "VeriGreen API"
    assert "/health" in body["paths"]
