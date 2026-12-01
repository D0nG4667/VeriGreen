"""Enrich raw LangGraph underwriting state with domain-computed offer terms and SDG 12 impact."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import asdict
from typing import Any

from verigreen_domain.impact import DEFAULT_UNIT_TARIFF_USD, estimate_sdg12_impact
from verigreen_domain.policy import DEFAULT_BASE_RATE_BPS, compute_offer_terms

EmberLookup = Callable[[str], float | None]


def _num(raw: Any, default: float) -> float:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    return val if math.isfinite(val) else default


def build_offer_terms(state: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return amortized offer terms only when active/approved and Z3 proved eligibility (SAT)."""
    if state.get("final_decision") in {"REJECTED", "MISSING_EVIDENCE"}:
        return None
    z3_res = dict(state.get("z3_result") or {})
    if z3_res.get("z3_status") != "SAT" or z3_res.get("approved_eligible") is not True:
        return None
    raw_app = dict(state.get("raw_application") or {})
    principal = _num(raw_app.get("requested_loan_usd"), 0.0)
    if principal <= 0:
        return None
    discount = int(_num(z3_res.get("green_rate_discount_bps"), 0.0))
    approved = int(_num(z3_res.get("approved_rate_bps"), DEFAULT_BASE_RATE_BPS - discount))
    base_rate = approved + discount
    return asdict(compute_offer_terms(principal, discount, base_rate_bps=base_rate))


def build_sdg12_impact(state: Mapping[str, Any], ember_lookup: EmberLookup) -> dict[str, Any]:
    """Estimate borrower solar displacement with the verified country Ember grid factor."""
    raw_app = dict(state.get("raw_application") or {})
    proof = dict(state.get("extracted_proof") or {})
    iso3 = str(state.get("country_iso3") or raw_app.get("country_iso3") or "NGA").upper()[:3]
    explicit_kwh = raw_app.get("kwh")
    base_energy = _num(proof.get("energy_spend_usd", raw_app.get("energy_spend_usd")), 0.0)
    base_solar = _num(
        proof.get("claimed_solar_share_pct", raw_app.get("claimed_solar_share_pct")), 0.0
    )
    has_switches = bool(proof.get("selected_switch_ids"))
    energy_spend = _num(proof.get("adjusted_energy_spend_usd", base_energy), base_energy)
    solar_share = _num(proof.get("adjusted_solar_share_pct", base_solar), base_solar)
    monthly_kwh = _num(explicit_kwh, 0.0) if explicit_kwh is not None else None
    estimate = estimate_sdg12_impact(
        country_iso3=iso3,
        monthly_energy_spend_usd=energy_spend,
        claimed_solar_share_pct=solar_share,
        ember_gco2_per_kwh=ember_lookup(iso3),
        unit_tariff_usd=_num(raw_app.get("unit_tariff_usd"), DEFAULT_UNIT_TARIFF_USD),
        monthly_grid_kwh=monthly_kwh,
        baseline_energy_spend_usd=base_energy if has_switches else None,
        baseline_solar_share_pct=base_solar if has_switches else None,
        baseline_monthly_grid_kwh=monthly_kwh if has_switches else None,
    )
    return asdict(estimate)
