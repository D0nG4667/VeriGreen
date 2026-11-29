"""Four pre-signed Zero-Key Judge Replay scenarios with valid SHA-256 REA chains."""

from __future__ import annotations

from typing import Any

from verigreen_domain.audit.hash_chain import (
    GENESIS_HASH,
    ChainEntry,
    compute_record_hash,
    verify_chain,
)


def _signed_chain(execution_prefix: str, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prev_hash = GENESIS_HASH
    signed: list[dict[str, Any]] = []
    entries: list[ChainEntry] = []
    for idx, item in enumerate(events, start=1):
        exec_id = f"{execution_prefix}_{idx:02d}"
        ts = f"2026-11-28T12:00:0{idx}+00:00"
        payload = item["payload"]
        record_hash = compute_record_hash(
            prev_hash=prev_hash,
            payload=payload,
            execution_id=exec_id,
            created_at_iso=ts,
        )
        signed.append(
            {
                "event_id": idx,
                "event_type": item["event_type"],
                "execution_id": exec_id,
                "prev_hash": prev_hash,
                "record_hash": record_hash,
                "created_at_iso": ts,
                "payload": payload,
            }
        )
        entries.append(
            ChainEntry(
                event_id=idx,
                prev_hash=prev_hash,
                payload=payload,
                execution_id=exec_id,
                created_at_iso=ts,
                record_hash=record_hash,
            )
        )
        prev_hash = record_hash

    audit = verify_chain(entries)
    if not audit.valid:
        raise AssertionError(f"Replay chain self-verification failed: {audit.reason}")
    return signed


def _build_replays() -> dict[str, dict[str, Any]]:
    lagos_chain = _signed_chain(
        "exec_nga",
        [
            {"event_type": "INGESTED", "payload": {"country_iso3": "NGA", "loan_usd": 1800}},
            {"event_type": "ML_SCORED", "payload": {"access_prob": 0.79, "green_score": 83.0}},
            {"event_type": "SKEPTIC_VERIFIED", "payload": {"verdict": "SURVIVED", "rules": []}},
            {"event_type": "Z3_PROVED", "payload": {"z3_status": "SAT", "discount_bps": 280}},
            {"event_type": "DISBURSED", "payload": {"rate_bps": 1520, "loan_usd": 1800}},
        ],
    )
    nairobi_chain = _signed_chain(
        "exec_ken",
        [
            {"event_type": "INGESTED", "payload": {"country_iso3": "KEN", "loan_usd": 1200}},
            {"event_type": "ML_SCORED", "payload": {"access_prob": 0.89, "green_score": 89.0}},
            {"event_type": "SKEPTIC_VERIFIED", "payload": {"verdict": "SURVIVED", "rules": []}},
            {"event_type": "Z3_PROVED", "payload": {"z3_status": "SAT", "discount_bps": 340}},
            {"event_type": "DISBURSED", "payload": {"rate_bps": 1460, "loan_usd": 1200}},
        ],
    )
    spoof_chain = _signed_chain(
        "exec_spoof",
        [
            {"event_type": "INGESTED", "payload": {"country_iso3": "ZAF", "loan_usd": 3000}},
            {"event_type": "ML_SCORED", "payload": {"access_prob": 0.74, "green_score": 42.0}},
            {
                "event_type": "SKEPTIC_REFUTED",
                "payload": {"verdict": "REFUTED", "rules": ["SK_REPLAY", "SK_PHYSICAL"]},
            },
            {
                "event_type": "Z3_PROVED",
                "payload": {
                    "z3_status": "UNSAT",
                    "violated": ["RULE_SKEPTIC_PROOF_SURVIVED"],
                },
            },
        ],
    )
    brown_chain = _signed_chain(
        "exec_brown",
        [
            {"event_type": "INGESTED", "payload": {"country_iso3": "EGY", "loan_usd": 4800}},
            {"event_type": "ML_SCORED", "payload": {"access_prob": 0.68, "green_score": 41.0}},
            {"event_type": "SKEPTIC_VERIFIED", "payload": {"verdict": "SURVIVED", "rules": []}},
            {
                "event_type": "Z3_PROVED",
                "payload": {
                    "z3_status": "UNSAT",
                    "violated": ["RULE_MAX_DSR_40_PCT", "RULE_SDG12_MIN_GREEN_SCORE_55"],
                },
            },
        ],
    )

    items = [
        {
            "replay_id": "lagos-coldchain-approved",
            "title": "Lagos Cold-Chain Agro-Processor",
            "country_iso3": "NGA",
            "outcome_label": "APPROVED (SAT, +280 bps Green Discount)",
            "final_decision": "APPROVED",
            "z3_status": "SAT",
            "skeptic_verdict": "SURVIVED",
            "green_rate_discount_bps": 280,
            "summary_banner": (
                "Verified Solar Cold-Chain Shift | Green Score 83.0/100 | "
                "Approved $1,800 Working Capital (-280 bps APR)"
            ),
            "ml_scoring": {
                "execution_id": "ml_exec_nga_replay",
                "access_prob": 0.7886,
                "green_score": 83.0,
                "scoring_mode": "signed_replay_fixture",
                "top_5_shap_drivers": [
                    {
                        "feature": "claimed_solar_share_pct",
                        "display_name": "Solar Cold-Chain Displacement (65%)",
                        "shap_impact": 0.34,
                        "direction": "positive",
                    },
                    {
                        "feature": "energy_intensity_ratio",
                        "display_name": "Energy Intensity Ratio (11.7%)",
                        "shap_impact": 0.19,
                        "direction": "positive",
                    },
                    {
                        "feature": "ext_unep_dmc_per_gdp",
                        "display_name": "Material Consumption per GDP (UNEP SDG 12.2.2)",
                        "shap_impact": -0.11,
                        "direction": "negative",
                    },
                ],
            },
            "z3_result": {
                "z3_status": "SAT",
                "approved_eligible": True,
                "green_rate_discount_bps": 280,
                "approved_rate_bps": 1520,
                "violated_covenants": [],
            },
            "skeptic_rule_hits": [],
            "skeptic_findings": [],
            "evidence_call_ids": ["ml_exec_nga_replay", "skeptic_chk_nga01", "z3_proof_nga01"],
            "phase_trace": [
                {"phase": "PLAN", "status": "ok"},
                {"phase": "EXECUTE", "status": "ok"},
                {"phase": "ANALYZE", "status": "ok"},
                {"phase": "SKEPTIC_CHALLENGE", "status": "SURVIVED"},
                {"phase": "DISBURSED", "status": "APPROVED"},
            ],
            "rea_chain": lagos_chain,
            "chain_verified": True,
            "sdg12_impact": {"co2e_avoided_kg_yr": 1480.0, "kwh_saved_yr": 3600.0},
        },
        {
            "replay_id": "nairobi-solar-approved",
            "title": "Nairobi Solar Micro-Kiosk",
            "country_iso3": "KEN",
            "outcome_label": "APPROVED (SAT, +340 bps Green Discount)",
            "final_decision": "APPROVED",
            "z3_status": "SAT",
            "skeptic_verdict": "SURVIVED",
            "green_rate_discount_bps": 340,
            "summary_banner": (
                "Verified Clean-Energy Shift | Green Score 89.0/100 | "
                "Approved $1,200 Working Capital (-340 bps APR)"
            ),
            "ml_scoring": {
                "execution_id": "ml_exec_ken_replay",
                "access_prob": 0.8976,
                "green_score": 89.0,
                "scoring_mode": "signed_replay_fixture",
                "top_5_shap_drivers": [
                    {
                        "feature": "ext_ember_renewables_share_pct",
                        "display_name": "Kenya Geothermal & Hydro Grid Mix",
                        "shap_impact": 0.42,
                        "direction": "positive",
                    },
                    {
                        "feature": "claimed_solar_share_pct",
                        "display_name": "Rooftop Solar Kiosk Share (85%)",
                        "shap_impact": 0.28,
                        "direction": "positive",
                    },
                ],
            },
            "z3_result": {
                "z3_status": "SAT",
                "approved_eligible": True,
                "green_rate_discount_bps": 340,
                "approved_rate_bps": 1460,
                "violated_covenants": [],
            },
            "skeptic_rule_hits": [],
            "skeptic_findings": [],
            "evidence_call_ids": ["ml_exec_ken_replay", "skeptic_chk_ken01", "z3_proof_ken01"],
            "phase_trace": [
                {"phase": "PLAN", "status": "ok"},
                {"phase": "EXECUTE", "status": "ok"},
                {"phase": "ANALYZE", "status": "ok"},
                {"phase": "SKEPTIC_CHALLENGE", "status": "SURVIVED"},
                {"phase": "DISBURSED", "status": "APPROVED"},
            ],
            "rea_chain": nairobi_chain,
            "chain_verified": True,
            "sdg12_impact": {"co2e_avoided_kg_yr": 1920.0, "kwh_saved_yr": 4200.0},
        },
        {
            "replay_id": "forged-diesel-refuted",
            "title": "Forged Diesel-Bill Greenwashing Claim",
            "country_iso3": "ZAF",
            "outcome_label": "REJECTED BY SKEPTIC (Duplicate phash + Physical Contradiction)",
            "final_decision": "REJECTED",
            "z3_status": "UNSAT",
            "skeptic_verdict": "REFUTED",
            "green_rate_discount_bps": 0,
            "summary_banner": (
                "Blocked Before Disbursement | Skeptic Refuted: Duplicate Receipt Hash & "
                "90% Solar Claim Contradicts $1,100 Diesel Spend"
            ),
            "ml_scoring": {
                "execution_id": "ml_exec_spoof_replay",
                "access_prob": 0.741,
                "green_score": 42.0,
                "scoring_mode": "signed_replay_fixture",
                "top_5_shap_drivers": [
                    {
                        "feature": "diesel_contradiction",
                        "display_name": "High Diesel Expenditure vs. Solar Claim",
                        "shap_impact": -0.49,
                        "direction": "negative",
                    }
                ],
            },
            "z3_result": {
                "z3_status": "UNSAT",
                "approved_eligible": False,
                "green_rate_discount_bps": 0,
                "approved_rate_bps": 1800,
                "violated_covenants": [
                    "RULE_SKEPTIC_PROOF_SURVIVED",
                    "RULE_SDG12_MIN_GREEN_SCORE_55",
                ],
            },
            "skeptic_rule_hits": ["SK_REPLAY", "SK_PHYSICAL"],
            "skeptic_findings": [
                "Proof matches prior submission (phash similarity 0.99).",
                "Physical energy intensity or solar-vs-diesel ratio violates thermodynamic bounds.",
            ],
            "evidence_call_ids": ["ml_exec_spoof_replay", "skeptic_chk_spoof", "z3_proof_spoof"],
            "phase_trace": [
                {"phase": "PLAN", "status": "ok"},
                {"phase": "EXECUTE", "status": "ok"},
                {"phase": "ANALYZE", "status": "ok"},
                {"phase": "SKEPTIC_CHALLENGE", "status": "REFUTED"},
                {"phase": "FINALIZE_GATE", "status": "REJECTED"},
            ],
            "rea_chain": spoof_chain,
            "chain_verified": True,
            "sdg12_impact": {"co2e_avoided_kg_yr": 0.0, "kwh_saved_yr": 0.0},
        },
        {
            "replay_id": "overleveraged-brown-unsat",
            "title": "Over-Leveraged Brown Manufacturing Plant",
            "country_iso3": "EGY",
            "outcome_label": "BLOCKED BY Z3 COVENANT (UNSAT Core)",
            "final_decision": "REJECTED",
            "z3_status": "UNSAT",
            "skeptic_verdict": "SURVIVED",
            "green_rate_discount_bps": 0,
            "summary_banner": (
                "Blocked by Z3 Formal Policy Gate | Violated Covenants: "
                "Max DSR > 40% & SDG 12 Score < 55"
            ),
            "ml_scoring": {
                "execution_id": "ml_exec_brown_replay",
                "access_prob": 0.682,
                "green_score": 41.0,
                "scoring_mode": "signed_replay_fixture",
                "top_5_shap_drivers": [
                    {
                        "feature": "ext_ember_gco2_per_kwh",
                        "display_name": "High Grid Fossil Share & Low Efficiency",
                        "shap_impact": -0.31,
                        "direction": "negative",
                    }
                ],
            },
            "z3_result": {
                "z3_status": "UNSAT",
                "approved_eligible": False,
                "green_rate_discount_bps": 0,
                "approved_rate_bps": 1800,
                "violated_covenants": [
                    "RULE_MAX_DSR_40_PCT",
                    "RULE_SDG12_MIN_GREEN_SCORE_55",
                ],
            },
            "skeptic_rule_hits": [],
            "skeptic_findings": [],
            "evidence_call_ids": ["ml_exec_brown_replay", "skeptic_chk_brown", "z3_proof_brown"],
            "phase_trace": [
                {"phase": "PLAN", "status": "ok"},
                {"phase": "EXECUTE", "status": "ok"},
                {"phase": "ANALYZE", "status": "ok"},
                {"phase": "SKEPTIC_CHALLENGE", "status": "SURVIVED"},
                {"phase": "FINALIZE_GATE", "status": "REJECTED"},
            ],
            "rea_chain": brown_chain,
            "chain_verified": True,
            "sdg12_impact": {"co2e_avoided_kg_yr": 0.0, "kwh_saved_yr": 0.0},
        },
    ]
    return {item["replay_id"]: item for item in items}


class ReplayService:
    """Serves pre-verified zero-key replay scenarios for judge and browser playback."""

    def __init__(self) -> None:
        self._replays = _build_replays()

    def list_summaries(self) -> list[dict[str, Any]]:
        return [
            {
                "replay_id": item["replay_id"],
                "title": item["title"],
                "country_iso3": item["country_iso3"],
                "outcome_label": item["outcome_label"],
                "final_decision": item["final_decision"],
                "z3_status": item["z3_status"],
                "skeptic_verdict": item["skeptic_verdict"],
                "green_rate_discount_bps": item["green_rate_discount_bps"],
            }
            for item in self._replays.values()
        ]

    def get_replay(self, replay_id: str) -> dict[str, Any] | None:
        return self._replays.get(replay_id)
