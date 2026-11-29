"""Stateless shared Green Switch evaluation for both live toggle preview and disbursement commit."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from verigreen_ai.ml.scorer import score_applicant_off_context
from verigreen_domain.policy import (
    DEFAULT_BASE_RATE_BPS,
    DEFAULT_TERM_MONTHS,
    PolicyInput,
    apply_green_switches,
    build_covenant_remediation,
    compute_offer_terms,
    evaluate_green_covenants,
    switches_for_industry,
)


def evaluate_green_switch_scenario(
    *,
    country_iso3: str,
    industry_isic: str,
    selected_switch_ids: Sequence[str],
    requested_loan_usd: float,
    monthly_verified_revenue_usd: float,
    existing_monthly_debt_usd: float,
    energy_spend_usd: float,
    claimed_solar_share_pct: float,
    diesel_receipts_usd: float,
    skeptic_survived: bool,
    repo_root: Path | None = None,
    term_months: int = DEFAULT_TERM_MONTHS,
    base_rate_bps: int = DEFAULT_BASE_RATE_BPS,
    include_shap: bool = False,
) -> dict[str, Any]:
    """Recompute adjusted energy inputs, ML green/access scores, Z3 proof, and offer terms."""
    t0 = time.perf_counter()
    iso3 = country_iso3.strip().upper()[:3] or "NGA"
    switched = apply_green_switches(
        industry_isic=industry_isic,
        switch_ids=selected_switch_ids,
        claimed_solar_share_pct=claimed_solar_share_pct,
        energy_spend_usd=energy_spend_usd,
        diesel_receipts_usd=diesel_receipts_usd,
    )
    rev = max(monthly_verified_revenue_usd, 1.0)
    ml_scoring = score_applicant_off_context(
        {
            "country_iso3": iso3,
            "claimed_solar_share_pct": switched.claimed_solar_share_pct,
            "monthly_verified_revenue_usd": rev,
            "energy_spend_usd": switched.energy_spend_usd,
            "switch_green_score_boost": switched.green_score_delta,
        },
        root=repo_root,
        include_shap=include_shap,
    )
    z3_result = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=requested_loan_usd,
            monthly_verified_revenue_usd=rev,
            existing_monthly_debt_usd=existing_monthly_debt_usd,
            access_prob=float(ml_scoring["access_prob"]),
            green_efficiency_score=float(ml_scoring["green_score"]),
            energy_intensity_ratio=switched.energy_spend_usd / rev,
            skeptic_survived=skeptic_survived,
            term_months=term_months,
            base_rate_bps=base_rate_bps,
        )
    )
    offer = (
        asdict(
            compute_offer_terms(
                requested_loan_usd,
                z3_result["green_rate_discount_bps"],
                term_months=term_months,
                base_rate_bps=base_rate_bps,
            )
        )
        if z3_result["z3_status"] == "SAT" and z3_result["approved_eligible"]
        else None
    )
    remediation = (
        []
        if z3_result["z3_status"] == "SAT"
        else build_covenant_remediation(z3_result["violated_covenants"])
    )
    catalog = [asdict(sw) for sw in switches_for_industry(switched.industry_isic)]
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "country_iso3": iso3,
        "industry_isic": switched.industry_isic,
        "available_switches": catalog,
        "selected_switch_ids": list(switched.selected_switch_ids),
        "adjusted_solar_share_pct": switched.claimed_solar_share_pct,
        "adjusted_energy_spend_usd": switched.energy_spend_usd,
        "adjusted_diesel_receipts_usd": switched.diesel_receipts_usd,
        "ml_scoring": ml_scoring,
        "z3_result": dict(z3_result),
        "offer_terms": offer,
        "remediation_guidance": remediation,
        "latency_ms": latency_ms,
    }
