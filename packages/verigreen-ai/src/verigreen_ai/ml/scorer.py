"""Off-context classical ML scoring service with cached TreeExplainer SHAP and prior fallback."""

from __future__ import annotations

import json
import logging
import math
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np

from verigreen_domain.schemas import ML_FEATURE_DISPLAY_NAMES

_LOG = logging.getLogger("verigreen.ml")


@dataclass(frozen=True)
class ApplicantMLFeatures:
    """Typed borrower + sovereign context payload passed to off-context ML scorer."""

    country_iso3: str = "NGA"
    year: int = 2024
    is_africa: bool | None = None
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


def _coerce_finite(raw: Any, default: float) -> float:
    """Convert raw numeric input to a finite float, returning default for None/NaN/inf/invalid."""
    if raw is None:
        return default
    if isinstance(raw, bool):
        return 1.0 if raw else 0.0
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    return val if math.isfinite(val) else default


@lru_cache(maxsize=4)
def _load_country_priors(quadrant_json_path: str, mtime_ns: int) -> dict[str, dict[str, Any]]:
    del mtime_ns
    path = Path(quadrant_json_path)
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return {}
    return {
        str(row["iso3"]).strip().upper(): row
        for row in rows
        if isinstance(row, dict) and row.get("iso3")
    }


@lru_cache(maxsize=8)
def _load_bundle_and_explainer(path_str: str, mtime_ns: int) -> tuple[dict[str, Any], Any]:
    """Load cached .joblib bundle together with a prebuilt shap.TreeExplainer."""
    del mtime_ns
    import joblib
    import shap

    bundle = dict(joblib.load(path_str))
    model = bundle["pipeline"].named_steps["model"]
    explainer = shap.TreeExplainer(model)
    return bundle, explainer


@lru_cache(maxsize=4)
def _load_live_models_cached(
    inc_str: str,
    inc_mtime_ns: int,
    eff_str: str,
    eff_mtime_ns: int,
) -> tuple[tuple[dict[str, Any], Any], tuple[dict[str, Any], Any]] | None:
    """Attempt loading LightGBM/XGBoost joblib models, caching unavailable native runtimes."""
    try:
        inc_pair = _load_bundle_and_explainer(inc_str, inc_mtime_ns)
        eff_pair = _load_bundle_and_explainer(eff_str, eff_mtime_ns)
        return inc_pair, eff_pair
    except Exception as exc:
        _LOG.warning(
            "Live joblib ML models unavailable (%s: %s); using deterministic country_prior_fallback.",
            type(exc).__name__,
            exc,
        )
        return None


def clear_live_ml_cache() -> None:
    """Reset cached joblib models and availability state (primarily for tests)."""
    _load_bundle_and_explainer.cache_clear()
    _load_live_models_cached.cache_clear()


def _try_load_live_models(
    inc_path: Path, eff_path: Path
) -> tuple[tuple[dict[str, Any], Any], tuple[dict[str, Any], Any]] | None:
    if not (inc_path.is_file() and eff_path.is_file()):
        return None
    return _load_live_models_cached(
        str(inc_path),
        inc_path.stat().st_mtime_ns,
        str(eff_path),
        eff_path.stat().st_mtime_ns,
    )


def is_live_ml_available(root: Path | None = None) -> bool:
    """Return True only when both joblib ML bundles and their native OpenMP runtime load cleanly."""
    repo_root = (root or Path.cwd()).resolve()
    processed_dir = repo_root / "data" / "processed"
    return (
        _try_load_live_models(
            processed_dir / "inclusion_model.joblib",
            processed_dir / "efficiency_model.joblib",
        )
        is not None
    )


def _feature_row_dict(
    payload: dict[str, Any],
    prior: dict[str, Any],
) -> dict[str, float]:
    def _num(key: str, default: float = float("nan")) -> float:
        raw = payload.get(key)
        if raw is None:
            raw = prior.get(key)
        return _coerce_finite(raw, default)

    default_africa = 1.0 if bool(prior.get("is_africa")) else 0.0
    default_year = _coerce_finite(prior.get("latest_year"), 2024.0)
    return {
        "findex_account_pct": _num("findex_account_pct"),
        "imf_fas_branches_per_100k": _num("imf_fas_branches_per_100k"),
        "imf_fas_atms_per_100k": _num("imf_fas_atms_per_100k"),
        "wb_private_credit_pct_gdp": _num("wb_private_credit_pct_gdp"),
        "wb_gdp_per_capita_usd": _num("wb_gdp_per_capita_usd"),
        "population": _num("population"),
        "is_africa": _num("is_africa", default_africa),
        "year": _coerce_finite(payload.get("year"), default_year),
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
    explainer: Any,
    row_dict: dict[str, float],
    *,
    is_classifier: bool,
    include_shap: bool = True,
) -> tuple[float, list[dict[str, Any]]]:
    pipe = bundle["pipeline"]
    cols: list[str] = list(bundle["feature_names"])
    display_map: dict[str, str] = dict(bundle.get("display_names", ML_FEATURE_DISPLAY_NAMES))
    x_raw = np.array([[row_dict.get(c, float("nan")) for c in cols]], dtype=np.float64)

    imputer = pipe.named_steps["imputer"]
    model = pipe.named_steps["model"]
    x_imp = np.asarray(imputer.transform(x_raw), dtype=np.float64)

    if is_classifier:
        score = float(model.predict_proba(x_imp)[0, 1])
    else:
        score = float(np.clip(model.predict(x_imp)[0], 0.0, 100.0))

    if not include_shap:
        return score, []

    raw_shap = explainer.shap_values(x_imp)
    if isinstance(raw_shap, list):
        vals = np.asarray(raw_shap[-1], dtype=np.float64)
        row_shap = vals[0]
    else:
        vals = np.asarray(raw_shap, dtype=np.float64)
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
                "driver_method": "tree_shap",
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
    *,
    include_shap: bool = True,
) -> dict[str, Any]:
    """Score financial readiness & SDG 12 resource efficiency off-context and return compact JSON."""
    t0 = time.perf_counter()
    repo_root = (root or Path.cwd()).resolve()
    processed_dir = repo_root / "data" / "processed"
    inc_path = processed_dir / "inclusion_model.joblib"
    eff_path = processed_dir / "efficiency_model.joblib"
    quad_path = processed_dir / "country_latest_quadrant.json"

    quad_mtime = quad_path.stat().st_mtime_ns if quad_path.is_file() else 0
    priors = _load_country_priors(str(quad_path), quad_mtime)
    iso3 = str(features.get("country_iso3") or "NGA").strip().upper() or "NGA"
    prior = priors.get(iso3, {})
    execution_id = f"ml_exec_{uuid4().hex[:12]}"

    solar_pct = min(max(_coerce_finite(features.get("claimed_solar_share_pct"), 0.0), 0.0), 100.0)
    rev = max(_coerce_finite(features.get("monthly_verified_revenue_usd"), 1500.0), 1.0)
    energy_usd = max(_coerce_finite(features.get("energy_spend_usd"), 120.0), 0.0)
    switch_boost = max(_coerce_finite(features.get("switch_green_score_boost"), 0.0), 0.0)
    energy_ratio = energy_usd / rev

    live_models = _try_load_live_models(inc_path, eff_path)
    live_succeeded = False
    if live_models is not None:
        try:
            (inc_bundle, inc_explainer), (eff_bundle, eff_explainer) = live_models
            row_dict = _feature_row_dict(features, prior)
            macro_access_prob, access_drivers = _explain_single_row(
                inc_bundle, inc_explainer, row_dict, is_classifier=True, include_shap=include_shap
            )
            macro_green_score, green_drivers = _explain_single_row(
                eff_bundle, eff_explainer, row_dict, is_classifier=False, include_shap=include_shap
            )
            combined_drivers = sorted(
                access_drivers + green_drivers,
                key=lambda item: abs(float(item["shap_impact"])),
                reverse=True,
            )[:5]
            model_version = str(inc_bundle.get("model_version", "verigreen-ml-v1.0"))
            scoring_mode = "joblib_live"
            driver_method = "tree_shap" if include_shap else "joblib_fast"
            live_succeeded = True
        except Exception as exc:
            _LOG.warning(
                "Live joblib inference failed (%s: %s); falling back to country_prior_fallback.",
                type(exc).__name__,
                exc,
            )

    if not live_succeeded:
        raw_prior_access = prior.get("axis1_financial_access_score")
        raw_prior_green = prior.get("axis2_resource_efficiency_score")
        prior_access = _coerce_finite(raw_prior_access, 50.0) / 100.0
        prior_green = _coerce_finite(raw_prior_green, 60.0)
        macro_access_prob = float(np.clip(prior_access, 0.0, 0.98))
        macro_green_score = float(np.clip(prior_green, 0.0, 99.0))
        combined_drivers = [
            {
                "axis": "resource_efficiency",
                "driver_method": "prior_heuristic",
                "feature": "claimed_solar_share_pct",
                "display_name": "Verified Clean Energy Share (%)",
                "feature_value": round(solar_pct, 2),
                "shap_impact": round(solar_pct / 200.0, 4),
                "direction": "positive" if solar_pct >= 20.0 else "negative",
            },
            {
                "axis": "financial_access",
                "driver_method": "prior_heuristic",
                "feature": "energy_intensity_ratio",
                "display_name": "Energy Spend to Monthly Revenue Ratio",
                "feature_value": round(energy_ratio, 4),
                "shap_impact": round(0.15 - energy_ratio, 4),
                "direction": "positive" if energy_ratio <= 0.15 else "negative",
            },
            {
                "axis": "financial_access",
                "driver_method": "prior_heuristic",
                "feature": "wb_private_credit_pct_gdp",
                "display_name": ML_FEATURE_DISPLAY_NAMES["wb_private_credit_pct_gdp"],
                "feature_value": prior.get("wb_private_credit_pct_gdp"),
                "shap_impact": 0.08,
                "direction": "positive",
            },
        ]
        model_version = "verigreen-prior-fallback-v1.0"
        scoring_mode = "country_prior_fallback"
        driver_method = "prior_heuristic"

    clean_bonus = solar_pct * 0.25
    efficiency_penalty = max(energy_ratio - 0.12, 0.0) * 60.0
    borrower_green_component = float(np.clip(60.0 + clean_bonus - efficiency_penalty, 0.0, 100.0))
    blended_green = float(
        np.clip(0.7 * macro_green_score + 0.3 * borrower_green_component + switch_boost, 0.0, 100.0)
    )
    borrower_access_bonus = 0.08 if energy_ratio <= 0.15 else 0.0
    blended_access = float(np.clip(0.85 * macro_access_prob + borrower_access_bonus, 0.01, 0.99))

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "execution_id": execution_id,
        "country_iso3": iso3,
        "access_prob": round(blended_access, 4),
        "green_score": round(blended_green, 2),
        "macro_access_prob": round(macro_access_prob, 4),
        "macro_green_score": round(macro_green_score, 2),
        "borrower_adjustment": {
            "borrower_green_component": round(borrower_green_component, 2),
            "borrower_access_bonus": round(borrower_access_bonus, 4),
            "energy_intensity_ratio": round(energy_ratio, 4),
        },
        "driver_method": driver_method,
        "top_5_shap_drivers": combined_drivers,
        "model_version": model_version,
        "scoring_mode": scoring_mode,
        "latency_ms": latency_ms,
    }
