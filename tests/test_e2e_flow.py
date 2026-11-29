"""End-to-end integration flow: Client -> FastAPI -> LangGraph -> ML -> Skeptic -> Z3 -> HITL -> REA Ledger."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.main import create_app


def test_full_end_to_end_underwriting_replay_and_tamper_detection() -> None:
    app = create_app()
    container = AppContainer(repo_root=Path.cwd())
    app.dependency_overrides[get_container] = lambda: container
    client = TestClient(app)

    # Step 1: Valid MSME submission enters AWAITING_CONSENT via LangGraph interrupt()
    start_resp = client.post(
        "/api/v1/underwrite",
        json={
            "country_iso3": "NGA",
            "industry_isic": "C10_AGRO_COLDCHAIN",
            "loan_tier": "micro",
            "requested_loan_usd": 1500.0,
            "monthly_verified_revenue_usd": 2400.0,
            "existing_monthly_debt_usd": 120.0,
            "energy_spend_usd": 180.0,
            "claimed_solar_share_pct": 75.0,
            "diesel_receipts_usd": 20.0,
            "green_efficiency_score": 83.0,
            "submitted_artifacts": ["utility_bill", "cashflow_3m"],
            "proof_phash": "e2e_phash_lagos_001",
        },
    )
    assert start_resp.status_code == 200
    paused = start_resp.json()
    assert paused["final_decision"] == "AWAITING_CONSENT"
    assert paused["skeptic_verdict"] == "SURVIVED"
    assert paused["z3_result"]["z3_status"] == "SAT"
    assert paused["z3_result"]["green_rate_discount_bps"] == 280
    assert len(paused["evidence_call_ids"]) >= 3

    # Step 2: Borrower signs human consent -> commits DISBURSED SHA-256 REA event
    app_id = paused["application_id"]
    consent_resp = client.post(
        f"/api/v1/underwrite/{app_id}/consent",
        json={"approved": True},
    )
    assert consent_resp.status_code == 200
    approved = consent_resp.json()
    assert approved["final_decision"] == "APPROVED"
    assert len(approved["record_hash"]) == 64

    # Step 3: Verify SHA-256 REA chain across all logged transitions
    verify_resp = client.post("/api/v1/audit/verify-chain", json={"application_id": app_id})
    assert verify_resp.status_code == 200
    assert verify_resp.json()["valid"] is True
    assert verify_resp.json()["checked_count"] == 6

    # Step 4: Replaying the same proof_phash on a new application must be caught by SK_REPLAY
    replay_attack = client.post(
        "/api/v1/underwrite",
        json={
            "country_iso3": "NGA",
            "requested_loan_usd": 1200.0,
            "monthly_verified_revenue_usd": 2200.0,
            "energy_spend_usd": 150.0,
            "claimed_solar_share_pct": 70.0,
            "green_efficiency_score": 80.0,
            "submitted_artifacts": ["utility_bill", "cashflow_3m"],
            "proof_phash": "e2e_phash_lagos_001",
        },
    )
    assert replay_attack.status_code == 200
    assert replay_attack.json()["final_decision"] == "REJECTED"
    assert replay_attack.json()["skeptic_verdict"] == "REFUTED"
    assert "SK_REPLAY" in replay_attack.json()["skeptic_rule_hits"]

    # Step 5: Simulate rogue DB tamper proves hash break without corrupting live ledger
    tamper = client.post("/api/v1/audit/simulate-tamper", json={"target_event_id": 2})
    assert tamper.status_code == 200
    t_body = tamper.json()
    assert t_body["tampered"] is True
    assert t_body["chain_valid"] is False
    assert t_body["corrupted_event_id"] == 2
    assert t_body["live_ledger_intact"] is True

    # Step 6: Ontology ledger query counts DISBURSED and other REA events honestly
    ont = client.post("/api/v1/ontology/ask", json={"question": "Summarize REA ledger events"})
    assert ont.status_code == 200
    assert len(ont.json()["rows"]) >= 1
