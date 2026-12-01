"""Fast HTTP contract and OpenAPI schema tests (mocked/offline data, millisecond runtime)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from verigreen_api.config import Settings
from verigreen_api.main import app, create_app


def test_root_and_health_endpoint_contract() -> None:
    client = TestClient(app)
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json() == {
        "service": "verigreen-api",
        "status": "ok",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "verigreen-api", "version": "0.1.0"}
    assert "X-Request-ID" in resp.headers


def test_cors_settings_parsing_and_preflight_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    # Default origins include localhost and 127.0.0.1
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("CORS_ORIGIN_REGEX", raising=False)
    default_settings = Settings(_env_file=None)
    assert default_settings.cors_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert default_settings.cors_origin_regex is None

    # JSON array input with trailing slashes stripped
    monkeypatch.setenv(
        "CORS_ORIGINS",
        '["https://verigreen.vercel.app/","http://localhost:3000/"]',
    )
    json_settings = Settings(_env_file=None)
    assert json_settings.cors_origins == ["https://verigreen.vercel.app", "http://localhost:3000"]

    # Comma-separated input with whitespace and trailing slashes stripped
    monkeypatch.setenv(
        "CORS_ORIGINS",
        " https://verigreen.vercel.app/ , http://localhost:3000/ , https://verigreen.vercel.app ",
    )
    monkeypatch.setenv("CORS_ORIGIN_REGEX", r"^https://.*verigreen.*\.vercel\.app$")
    csv_settings = Settings(_env_file=None)
    assert csv_settings.cors_origins == ["https://verigreen.vercel.app", "http://localhost:3000"]
    assert csv_settings.cors_origin_regex == r"^https://.*verigreen.*\.vercel\.app$"

    # Empty regex string normalizes cleanly to None
    monkeypatch.setenv("CORS_ORIGIN_REGEX", "   ")
    assert Settings(_env_file=None).cors_origin_regex is None

    # Preflight OPTIONS checks on freshly configured app
    monkeypatch.setenv("CORS_ORIGIN_REGEX", r"^https://.*verigreen.*\.vercel\.app$")
    cors_client = TestClient(create_app())

    allowed = cors_client.options(
        "/api/v1/underwrite",
        headers={
            "Origin": "https://verigreen.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "https://verigreen.vercel.app"

    preview = cors_client.options(
        "/api/v1/quadrants",
        headers={
            "Origin": "https://verigreen-git-preview-abc.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preview.status_code == 200
    assert (
        preview.headers.get("access-control-allow-origin")
        == "https://verigreen-git-preview-abc.vercel.app"
    )

    rejected = cors_client.options(
        "/api/v1/underwrite",
        headers={
            "Origin": "https://unapproved-origin.invalid",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers


def test_openapi_schema_generated() -> None:
    client = TestClient(app)
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    for required_path in (
        "/health",
        "/api/v1/status",
        "/api/v1/underwrite",
        "/api/v1/underwrite/stream",
        "/api/v1/underwrite/simulate-switches",
        "/api/v1/underwrite/extract-bill",
        "/api/v1/underwrite/{application_id}/consent",
        "/api/v1/underwrite/{application_id}/reapply-switches",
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

    # Runtime operational status endpoint
    st = client.get("/api/v1/status")
    assert st.status_code == 200
    st_body = st.json()
    assert st_body["status"] == "ok"
    assert st_body["storage_mode"] in {"postgres", "in_memory"}
    assert st_body["ml_mode"] in {"joblib_live", "country_prior_fallback"}
    assert st_body["verified_sovereigns_count"] >= 150

    # Zero-eligible country scope (ZAF at threshold 55) must return 0 MSMEs and $0 shifted
    zaf_sim = client.post(
        "/api/v1/simulate",
        json={
            "region": "Country",
            "country_iso3": "ZAF",
            "concessional_pool_usd_millions": 25.0,
            "green_rate_subsidy_bps": 250,
            "min_green_score_threshold": 55.0,
            "avg_msme_loan_usd": 2500.0,
        },
    )
    assert zaf_sim.status_code == 200
    zaf_body = zaf_sim.json()
    assert zaf_body["eligible_markets_count"] == 0
    assert zaf_body["msmes_banked_projected"] == 0
    assert zaf_body["capital_shifted_to_alpha_usd"] == 0.0
    assert zaf_body["co2e_tonnes_avoided_annual"] == 0.0

    # Africa SDG 12 query must route to Africa Alpha (never hijacked into synthetic corporate table)
    africa_sdg = client.post(
        "/api/v1/ontology/ask",
        json={"question": "What is the SDG 12 score of Kenya in Africa?"},
    )
    assert africa_sdg.status_code == 200
    assert africa_sdg.json()["certified_kpi_id"] == "kpi_africa_underserved_green_alpha_top10"

    # Words containing substring "rea" ("greatest", "break") must not hijack into REA ledger
    greatest_q = client.post(
        "/api/v1/ontology/ask",
        json={"question": "Which African countries have the greatest SDG 12 score?"},
    )
    assert greatest_q.status_code == 200
    assert greatest_q.json()["certified_kpi_id"] == "kpi_africa_underserved_green_alpha_top10"
