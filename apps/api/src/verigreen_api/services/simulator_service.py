"""Deterministic What-If Concessional Policy & SDG 12 Impact Simulator over Gold SSOT."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from verigreen_domain.policy.simulator import SimulatorParams, compute_policy_simulation


@lru_cache(maxsize=4)
def _load_gold_json(path_str: str, mtime_ns: int) -> Any:
    del mtime_ns
    path = Path(path_str)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


class SimulatorService:
    """Computes sovereign quadrants and delegates policy math to pure verigreen-domain."""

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

    def _load_quality_report(self) -> dict[str, Any]:
        q_path = self._root / "data" / "processed" / "data_quality_report.json"
        if not q_path.is_file():
            return {}
        data = _load_gold_json(str(q_path), q_path.stat().st_mtime_ns)
        return dict(data) if isinstance(data, dict) else {}

    def get_ember_factor(self, iso3: str) -> float | None:
        """Return the verified country Ember grid factor (gCO2/kWh) or None when unavailable."""
        target = iso3.strip().upper()
        for row in self._load_sovereigns():
            if str(row.get("iso3", "")).upper() == target:
                raw = row.get("ext_ember_gco2_per_kwh")
                return float(raw) if isinstance(raw, (int, float)) else None
        return None

    def get_quadrants_snapshot(self) -> dict[str, Any]:
        metrics = self._load_metrics()
        quality = self._load_quality_report()
        sovereigns = self._load_sovereigns()
        thresholds = quality.get("latest_median_thresholds") or {
            "axis1_access": 53.53,
            "axis2_efficiency": 60.02,
        }
        return {
            "headline_kpis": metrics.get("headline_kpis", {}),
            "quadrant_counts_global": metrics.get("quadrant_counts_global", {}),
            "quadrant_counts_africa": metrics.get("quadrant_counts_africa", {}),
            "latest_median_thresholds": {
                "axis1_access": float(thresholds.get("axis1_access", 53.53)),
                "axis2_efficiency": float(thresholds.get("axis2_efficiency", 60.02)),
            },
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
        sovereigns = self._load_sovereigns()
        params = SimulatorParams(
            region=region,
            country_iso3=country_iso3,
            concessional_pool_usd_millions=concessional_pool_usd_millions,
            green_rate_subsidy_bps=green_rate_subsidy_bps,
            min_green_score_threshold=min_green_score_threshold,
            avg_msme_loan_usd=avg_msme_loan_usd,
        )
        return compute_policy_simulation(params, sovereigns)
