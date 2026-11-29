"""Pure domain deterministic policy simulator for SDG 12 & Underserved Green Alpha."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SimulatorParams:
    """Validated What-If Concessional Pool, Subsidy & SDG 12 threshold parameters."""

    region: str
    country_iso3: str | None
    concessional_pool_usd_millions: float
    green_rate_subsidy_bps: int
    min_green_score_threshold: float
    avg_msme_loan_usd: float


def compute_policy_simulation(
    params: SimulatorParams,
    sovereigns: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Compute MSMEs banked, alpha capital shift, MWh displaced, CO2e, and material intensity."""
    verified = [r for r in sovereigns if r.get("has_complete_dual_axis_evidence")]
    if params.region == "Africa":
        scoped = [r for r in verified if r.get("is_africa")]
    elif params.region == "Country":
        if not params.country_iso3:
            raise ValueError("country_iso3 is required when region is 'Country'.")
        target = params.country_iso3.strip().upper()
        scoped = [r for r in verified if str(r.get("iso3", "")).upper() == target]
        if not scoped:
            raise LookupError(f"Unknown or unverified country_iso3: {target}")
    else:
        scoped = verified

    eligible = [
        r
        for r in scoped
        if float(r.get("axis2_resource_efficiency_score") or 0.0)
        >= params.min_green_score_threshold
    ]
    alpha = [r for r in eligible if r.get("quadrant_id") == "underserved_green_alpha"]

    pool_usd = params.concessional_pool_usd_millions * 1_000_000.0
    ember_vals = [
        float(r["ext_ember_gco2_per_kwh"])
        for r in (eligible or scoped)
        if r.get("ext_ember_gco2_per_kwh") is not None
    ]
    weighted_ember = sum(ember_vals) / len(ember_vals) if ember_vals else 391.01

    if not eligible:
        return {
            "region": params.region,
            "country_iso3": params.country_iso3.upper() if params.country_iso3 else None,
            "eligible_markets_count": 0,
            "underserved_alpha_markets_count": 0,
            "msmes_banked_projected": 0,
            "capital_deployed_usd": 0.0,
            "capital_shifted_to_alpha_usd": 0.0,
            "energy_mwh_displaced_annual": 0.0,
            "co2e_tonnes_avoided_annual": 0.0,
            "material_intensity_reduction_pct": 0.0,
            "weighted_ember_gco2_per_kwh": round(weighted_ember, 2),
            "estimated_borrower_interest_saved_usd": 0.0,
        }

    msmes_banked = int(pool_usd / params.avg_msme_loan_usd)
    alpha_ratio = len(alpha) / len(eligible)
    capital_shifted_to_alpha = round(pool_usd * alpha_ratio, 2)

    subsidy_multiplier = 1.0 + (params.green_rate_subsidy_bps / 450.0) * 0.35
    kwh_displaced_per_msme = 3600.0 * subsidy_multiplier
    mwh_displaced = (msmes_banked * kwh_displaced_per_msme) / 1000.0
    co2e_tonnes = (mwh_displaced * weighted_ember) / 1000.0

    dmc_vals = [
        float(r["ext_unep_dmc_per_gdp"])
        for r in eligible
        if r.get("ext_unep_dmc_per_gdp") is not None
    ]
    mean_dmc = sum(dmc_vals) / len(dmc_vals) if dmc_vals else 1.5
    material_reduction_pct = min(
        28.0, (params.green_rate_subsidy_bps / 450.0) * 14.0 + (2.5 / max(mean_dmc, 0.5))
    )
    interest_saved = pool_usd * (params.green_rate_subsidy_bps / 10_000.0)

    return {
        "region": params.region,
        "country_iso3": params.country_iso3.upper() if params.country_iso3 else None,
        "eligible_markets_count": len(eligible),
        "underserved_alpha_markets_count": len(alpha),
        "msmes_banked_projected": msmes_banked,
        "capital_deployed_usd": round(pool_usd, 2),
        "capital_shifted_to_alpha_usd": capital_shifted_to_alpha,
        "energy_mwh_displaced_annual": round(mwh_displaced, 2),
        "co2e_tonnes_avoided_annual": round(co2e_tonnes, 2),
        "material_intensity_reduction_pct": round(material_reduction_pct, 2),
        "weighted_ember_gco2_per_kwh": round(weighted_ember, 2),
        "estimated_borrower_interest_saved_usd": round(interest_saved, 2),
    }
