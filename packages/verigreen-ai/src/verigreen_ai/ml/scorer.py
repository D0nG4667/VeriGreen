"""Off-context classical ML scoring service with TreeExplainer SHAP and prior fallback."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

import joblib
import numpy as np
import shap

_FALLBACK_DISPLAY_NAMES: dict[str, str] = {
    "wb_private_credit_pct_gdp": "Domestic Private Credit (% of GDP)",
    "claimed_solar_share_pct": "Verified Clean Energy Share (%)",
    "energy_intensity_ratio": "Energy Spend to Monthly Revenue Ratio",
}


@dataclass(frozen=True)
class ApplicantMLFeatures:
    """Typed borrower + sovereign context payload passed to off-context ML scorer."""

    country_iso3: str = "NGA"
    year: int = 2024
    is_africa: bool = True
    claimed_solar_share_pct: float = 0.0
    monthly_verified_revenue_usd: float = 1500.0
    energy_spend_usd: float = 120.0
    findex_account_pct: float | None = None
    imf_fas_branches_per_100k: float | None = None
    imf_fas_atms_per_100k: float | None = None
    wb_private_credit_pct_gdp: float | None = None
    wb_gdp_per_capita_usd: float | None = None
    population: float | None = None
    wb_electricity_access_pct: float | None = None
    wb_clean_cooking_pct: float | None = None
    wb_renewable_energy_pct: float | None = None
    ext_unep_dmc_per_gdp: float | None = None
    ext_unep_dmc_per_capita: float | None = None
    ext_ember_gco2_per_kwh: float | None = None
    ext_ember_renewables_share_pct: float | None = None


@lru_cache(maxsize=4)
def _load_country_priors(quadrant_json_path: str) -> dict[str, dict[str, Any]]:
    path = Path(quadrant_json_path)
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return {}
    return {
        str(row["iso3"]).upper(): row for row in rows if isinstance(row, dict) and row.get("iso3")
    }


@lru_cache(maxsize=4)
def _load_joblib_bundle(path_str: str) -> dict[str, Any]:
    return dict(joblib.load(path_str))


def _feature_row_dict(
    payload: dict[str, Any],
    prior: dict[str, Any],
) -> dict[str, float]:
    def _num(key: str, default: float = float("nan")) -> float:
        raw = payload.get(key)
        if raw is None:
            raw = prior.get(key)
        if raw is None:
            return default
        if isinstance(raw, bool):
            return 1.0 if raw else 0.0
        return float(raw)

    return {
        "findex_account_pct": _num("findex_account_pct"),
        "imf_fas_branches_per_100k": _num("imf_fas_branches_per_100k"),
        "imf_fas_atms_per_100k": _num("imf_fas_atms_per_100k"),
        "wb_private_credit_pct_gdp": _num("wb_private_credit_pct_gdp"),
        "wb_gdp_per_capita_usd": _num("wb_gdp_per_capita_usd"),
        "population": _num("population"),
        "is_africa": _num("is_africa", 1.0 if prior.get("is_africa") else 0.0),
        "year": float(payload.get("year") or prior.get("latest_year") or 2024),
        "wb_electricity_access_pct": _num("wb_electricity_access_pct"),
        "wb_clean_cooking_pct": _num("wb_clean_cooking_pct"),
        "wb_renewable_energy_pct": _num("wb_renewable_energy_pct"),
        "ext_unep_dmc_per_gdp": _num("ext_unep_dmc_per_gdp"),
        "ext_unep_dmc_per_capita": _num("ext_unep_dmc_per_capita"),
        "ext_ember_gco2_per_kwh": _num("ext_ember_gco2_per_kwh"),
        "ext_ember_renewables_share_pct": _num("ext_ember_renewables_share_pct"),
    }


def _explain_single_row(
    bundle: dict[str, Any],
    row_dict: dict[str, float],
    *,
    is_classifier: bool,
) -> tuple[float, list[dict[str, Any]]]:
    pipe = bundle["pipeline"]
    cols: list[str] = list(bundle["feature_names"])
    display_map: dict[str, str] = dict(bundle.get("display_names", _FALLBACK_DISPLAY_NAMES))
    x_raw = np.array([[row_dict.get(c, float("nan")) for c in cols]], dtype=np.float64)

    imputer = pipe.named_steps["imputer"]
    model = pipe.named_steps["model"]
    x_imp = np.asarray(imputer.transform(x_raw), dtype=np.float64)

    if is_classifier:
        score = float(model.predict_proba(x_imp)[0, 1])
    else:
        score = float(np.clip(model.predict(x_imp)[0], 0.0, 100.0))

    explainer = shap.TreeExplainer(model)
    exp = explainer(x_imp)
    vals = np.asarray(exp.values, dtype=np.float64)
    row_shap = vals[0, :, 1] if vals.ndim == 3 else vals[0]

    order = np.argsort(-np.abs(row_shap))[:5]
    drivers: list[dict[str, Any]] = []
    for idx in order:
        col = cols[int(idx)]
        val = float(x_raw[0, int(idx)])
        sv = float(row_shap[int(idx)])
        drivers.append(
            {
                "axis": "financial_access" if is_classifier else "resource_efficiency",
                "feature": col,
                "display_name": display_map.get(col, col),
                "feature_value": None if np.isnan(val) else round(val, 4),
                "shap_impact": round(sv, 6),
                "direction": "positive" if sv >= 0.0 else "negative",
            }
        )
    return score, drivers


def score_applicant_off_context(
    features: dict[str, Any],
    root: Path | None = None,
) -> dict[str, Any]:
    """Score financial readiness & SDG 12 resource efficiency off-context and return compact JSON."""
    t0 = time.perf_counter()
    repo_root = (root or Path.cwd()).resolve()
    processed_dir = repo_root / "data" / "processed"
    inc_path = processed_dir / "inclusion_model.joblib"
    eff_path = processed_dir / "efficiency_model.joblib"
    quad_path = processed_dir / "country_latest_quadrant.json"

    priors = _load_country_priors(str(quad_path))
    iso3 = str(features.get("country_iso3", "NGA")).upper()
    prior = priors.get(iso3, {})
    execution_id = f"ml_exec_{uuid4().hex[:12]}"

    solar_pct = float(features.get("claimed_solar_share_pct", 0.0))
    rev = max(float(features.get("monthly_verified_revenue_usd", 1500.0)), 1.0)
    energy_usd = max(float(features.get("energy_spend_usd", 120.0)), 0.0)
    energy_ratio = energy_usd / rev

    if inc_path.is_file() and eff_path.is_file():
        inc_bundle = _load_joblib_bundle(str(inc_path))
        eff_bundle = _load_joblib_bundle(str(eff_path))
        row_dict = _feature_row_dict(features, prior)
        macro_access_prob, access_drivers = _explain_single_row(
            inc_bundle, row_dict, is_classifier=True
        )
        macro_green_score, green_drivers = _explain_single_row(
            eff_bundle, row_dict, is_classifier=False
        )
        combined_drivers = sorted(
            access_drivers + green_drivers,
            key=lambda item: abs(float(item["shap_impact"])),
            reverse=True,
        )[:5]
        model_version = str(inc_bundle.get("model_version", "verigreen-ml-v1.0"))
        scoring_mode = "joblib_live"
    else:
        prior_access = float(prior.get("axis1_financial_access_score") or 50.0) / 100.0
        prior_green = float(prior.get("axis2_resource_efficiency_score") or 60.0)
        macro_access_prob = float(np.clip(prior_access, 0.05, 0.98))
        macro_green_score = float(np.clip(prior_green, 5.0, 99.0))
        combined_drivers = [
            {
                "axis": "resource_efficiency",
                "feature": "claimed_solar_share_pct",
                "display_name": "Verified Clean Energy Share (%)",
                "feature_value": round(solar_pct, 2),
                "shap_impact": round(solar_pct / 200.0, 4),
                "direction": "positive" if solar_pct >= 20.0 else "negative",
            },
            {
                "axis": "financial_access",
                "feature": "energy_intensity_ratio",
                "display_name": "Energy Spend to Monthly Revenue Ratio",
                "feature_value": round(energy_ratio, 4),
                "shap_impact": round(0.15 - energy_ratio, 4),
                "direction": "positive" if energy_ratio <= 0.15 else "negative",
            },
            {
                "axis": "financial_access",
                "feature": "wb_private_credit_pct_gdp",
                "display_name": _FALLBACK_DISPLAY_NAMES["wb_private_credit_pct_gdp"],
                "feature_value": prior.get("wb_private_credit_pct_gdp"),
                "shap_impact": 0.08,
                "direction": "positive",
            },
        ]
        model_version = "verigreen-prior-fallback-v1.0"
        scoring_mode = "country_prior_fallback"

    clean_bonus = min(max(solar_pct, 0.0), 100.0) * 0.25
    efficiency_penalty = max(energy_ratio - 0.12, 0.0) * 60.0
    blended_green = float(
        np.clip(
            0.7 * macro_green_score + 0.3 * (60.0 + clean_bonus - efficiency_penalty), 0.0, 100.0
        )
    )
    blended_access = float(
        np.clip(0.85 * macro_access_prob + (0.08 if energy_ratio <= 0.15 else 0.0), 0.01, 0.99)
    )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "execution_id": execution_id,
        "country_iso3": iso3,
        "access_prob": round(blended_access, 4),
        "green_score": round(blended_green, 2),
        "top_5_shap_drivers": combined_drivers,
        "model_version": model_version,
        "scoring_mode": scoring_mode,
        "latency_ms": latency_ms,
    }
