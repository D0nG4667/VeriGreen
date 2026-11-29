"""Fast HTTP contract and OpenAPI schema tests (mocked/offline data, millisecond runtime)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from verigreen_api.main import app


def test_health_endpoint_contract() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "verigreen-api", "version": "0.1.0"}
    assert "X-Request-ID" in resp.headers


def test_openapi_schema_generated() -> None:
    client = TestClient(app)
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    for required_path in (
        "/health",
        "/api/v1/underwrite",
        "/api/v1/underwrite/stream",
        "/api/v1/underwrite/{application_id}/consent",
        "/api/v1/replay",
        "/api/v1/replay/{replay_id}",
        "/api/v1/quadrants",
        "/api/v1/simulate",
        "/api/v1/audit/verify-chain",
        "/api/v1/audit/simulate-tamper",
        "/api/v1/ontology/ask",
        "/api/v1/ontology/ask/stream",
        "/api/v1/ontology/kpis",
    ):
        assert required_path in paths


def test_replay_quadrants_simulate_and_ontology_contracts() -> None:
    client = TestClient(app)

    replays = client.get("/api/v1/replay")
    assert replays.status_code == 200
    items = replays.json()
    assert len(items) == 4
    first = client.get(f"/api/v1/replay/{items[0]['replay_id']}")
    assert first.status_code == 200
    assert first.json()["chain_verified"] is True
    assert client.get("/api/v1/replay/unknown-id").status_code == 404

    quads = client.get("/api/v1/quadrants")
    assert quads.status_code == 200
    assert len(quads.json()["sovereigns"]) >= 200

    sim = client.post(
        "/api/v1/simulate",
        json={
            "region": "Africa",
            "concessional_pool_usd_millions": 20.0,
            "green_rate_subsidy_bps": 300,
            "min_green_score_threshold": 55.0,
            "avg_msme_loan_usd": 2000.0,
        },
    )
    assert sim.status_code == 200
    sim_body = sim.json()
    assert sim_body["msmes_banked_projected"] == 10000
    assert sim_body["co2e_tonnes_avoided_annual"] > 0

    assert (
        client.post(
            "/api/v1/simulate", json={"region": "Country", "country_iso3": "XYZ"}
        ).status_code
        == 404
    )
    assert client.post("/api/v1/simulate", json={"region": "Country"}).status_code == 422

    ont = client.post("/api/v1/ontology/ask", json={"question": "Show top Africa Green Alpha"})
    assert ont.status_code == 200
    ont_body = ont.json()
    assert ont_body["source_mode"] == "certified_sql_fallback"
    assert ont_body["answerable"] is True
    assert ont_body["status"] == "ANSWERED"
    assert ont_body["evidence_call_id"].startswith("ontology:")
    assert len(ont_body["result_sha256"]) == 64

    kpis = client.get("/api/v1/ontology/kpis")
    assert kpis.status_code == 200
    assert len(kpis.json()["kpis"]) == 6

    ont_sse = client.post(
        "/api/v1/ontology/ask/stream",
        json={"question": "Summarize global verified quadrant distribution"},
    )
    assert ont_sse.status_code == 200
    assert "event: readiness" in ont_sse.text
    assert "event: sql_executed" in ont_sse.text
    assert "event: result" in ont_sse.text

    unans = client.post(
        "/api/v1/ontology/ask",
        json={"question": "Show live hourly factory smart-meter kWh readings"},
    )
    assert unans.status_code == 200
    assert unans.json()["answerable"] is False
    assert unans.json()["status"] == "UNANSWERABLE"
    assert unans.json()["rows"] == []

    unans_sse = client.post(
        "/api/v1/ontology/ask/stream",
        json={"question": "Show live hourly factory smart-meter kWh readings"},
    )
    assert unans_sse.status_code == 200
    assert "UNANSWERABLE" in unans_sse.text
