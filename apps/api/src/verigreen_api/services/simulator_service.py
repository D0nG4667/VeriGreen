"""Deterministic What-If Concessional Policy & SDG 12 Impact Simulator over Gold SSOT."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


@lru_cache(maxsize=4)
def _load_gold_json(path_str: str, mtime_ns: int) -> Any:
    del mtime_ns
    path = Path(path_str)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


class SimulatorService:
    """Computes sovereign quadrants and deterministic subsidy-to-SDG-12 policy simulations."""

    def __init__(self, repo_root: Path) -> None:
        self._root = repo_root

    def _load_sovereigns(self) -> list[dict[str, Any]]:
        q_path = self._root / "data" / "processed" / "country_latest_quadrant.json"
        if not q_path.is_file():
            return []
        rows = _load_gold_json(str(q_path), q_path.stat().st_mtime_ns)
        return list(rows) if isinstance(rows, list) else []

    def _load_metrics(self) -> dict[str, Any]:
        m_path = self._root / "data" / "gold" / "executive_metrics.json"
        if not m_path.is_file():
            return {}
        data = _load_gold_json(str(m_path), m_path.stat().st_mtime_ns)
        return dict(data) if isinstance(data, dict) else {}

    def get_quadrants_snapshot(self) -> dict[str, Any]:
        metrics = self._load_metrics()
        sovereigns = self._load_sovereigns()
        return {
            "headline_kpis": metrics.get("headline_kpis", {}),
            "quadrant_counts_global": metrics.get("quadrant_counts_global", {}),
            "quadrant_counts_africa": metrics.get("quadrant_counts_africa", {}),
            "sovereigns": sovereigns,
        }

    def run_simulation(
        self,
        *,
        region: str,
        country_iso3: str | None,
        concessional_pool_usd_millions: float,
        green_rate_subsidy_bps: int,
        min_green_score_threshold: float,
        avg_msme_loan_usd: float,
    ) -> dict[str, Any]:
        rows = self._load_sovereigns()
        verified = [r for r in rows if r.get("has_complete_dual_axis_evidence")]
        if region == "Africa":
            scoped = [r for r in verified if r.get("is_africa")]
        elif region == "Country" and country_iso3:
            target = country_iso3.strip().upper()
            scoped = [r for r in verified if str(r.get("iso3", "")).upper() == target]
        else:
            scoped = verified

        if not scoped:
            scoped = verified

        eligible = [
            r
            for r in scoped
            if float(r.get("axis2_resource_efficiency_score") or 0.0) >= min_green_score_threshold
        ]
        alpha = [r for r in eligible if r.get("quadrant_id") == "underserved_green_alpha"]

        pool_usd = concessional_pool_usd_millions * 1_000_000.0
        msmes_banked = int(pool_usd / avg_msme_loan_usd)
        alpha_ratio = len(alpha) / len(eligible) if eligible else 0.35
        capital_shifted_to_alpha = round(pool_usd * alpha_ratio, 2)

        ember_vals = [
            float(r["ext_ember_gco2_per_kwh"])
            for r in (eligible or scoped)
            if r.get("ext_ember_gco2_per_kwh") is not None
        ]
        weighted_ember = sum(ember_vals) / len(ember_vals) if ember_vals else 391.01

        subsidy_multiplier = 1.0 + (green_rate_subsidy_bps / 450.0) * 0.35
        kwh_displaced_per_msme = 3600.0 * subsidy_multiplier
        mwh_displaced = (msmes_banked * kwh_displaced_per_msme) / 1000.0
        co2e_tonnes = (mwh_displaced * weighted_ember) / 1000.0

        dmc_vals = [
            float(r["ext_unep_dmc_per_gdp"])
            for r in (eligible or scoped)
            if r.get("ext_unep_dmc_per_gdp") is not None
        ]
        mean_dmc = sum(dmc_vals) / len(dmc_vals) if dmc_vals else 1.5
        material_reduction_pct = min(
            28.0, (green_rate_subsidy_bps / 450.0) * 14.0 + (2.5 / max(mean_dmc, 0.5))
        )
        interest_saved = pool_usd * (green_rate_subsidy_bps / 10_000.0)

        return {
            "region": region,
            "country_iso3": country_iso3.upper() if country_iso3 else None,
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
