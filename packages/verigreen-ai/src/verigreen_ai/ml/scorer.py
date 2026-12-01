"""Off-context classical ML scoring service with OOF calibration, causal residual XGB, and SHAP."""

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
MAX_CAUSAL_ANCHOR_GAP_YEARS = 4


@dataclass(frozen=True)
class ApplicantMLFeatures:
    """Typed borrower + sovereign context payload passed to off-context ML scorer."""

    country_iso3: str = "NGA"
    year: int | None = None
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
def _load_bundle_and_explainer(
    path_str: str, mtime_ns: int
) -> tuple[dict[str, Any], Any, Any | None]:
    """Load cached .joblib bundle together with prebuilt shap.TreeExplainer(s)."""
    del mtime_ns
    import joblib
    import shap

    bundle = dict(joblib.load(path_str))
    model = bundle["pipeline"].named_steps["model"]
    explainer = shap.TreeExplainer(model)
    cold_explainer = None
    cold_pipe = bundle.get("cold_start_pipeline")
    if cold_pipe is not None:
        cold_explainer = shap.TreeExplainer(cold_pipe.named_steps["model"])
    return bundle, explainer, cold_explainer


@lru_cache(maxsize=4)
def _load_live_models_cached(
    inc_str: str,
    inc_mtime_ns: int,
    eff_str: str,
    eff_mtime_ns: int,
) -> (
    tuple[
        tuple[dict[str, Any], Any, Any | None],
        tuple[dict[str, Any], Any, Any | None],
    ]
    | None
):
    """Attempt loading LightGBM/XGBoost joblib models, caching unavailable native runtimes."""
    try:
        inc_triple = _load_bundle_and_explainer(inc_str, inc_mtime_ns)
        eff_triple = _load_bundle_and_explainer(eff_str, eff_mtime_ns)
        return inc_triple, eff_triple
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
) -> (
    tuple[
        tuple[dict[str, Any], Any, Any | None],
        tuple[dict[str, Any], Any, Any | None],
    ]
    | None
):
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


def _explain_pipeline_row(
    pipe: Any,
    cols: list[str],
    display_map: dict[str, str],
    explainer: Any,
    row_dict: dict[str, float],
    *,
    is_classifier: bool,
    calibrated_model: Any | None = None,
    clip_regression: bool = True,
    shap_unit: str = "log_odds",
    include_shap: bool = True,
) -> tuple[float, list[dict[str, Any]]]:
    x_raw = np.array([[row_dict.get(c, float("nan")) for c in cols]], dtype=np.float64)

    imputer = pipe.named_steps["imputer"]
    model = pipe.named_steps["model"]
    x_imp = np.asarray(imputer.transform(x_raw), dtype=np.float64)

    if is_classifier:
        if calibrated_model is not None:
            cal_classes = list(getattr(calibrated_model, "classes_", [0, 1]))
            cal_proba = np.asarray(calibrated_model.predict_proba(x_raw), dtype=np.float64)
            score = float(
                np.clip(cal_proba[0, cal_classes.index(1)] if 1 in cal_classes else 0.0, 0.0, 1.0)
            )
        else:
            score = float(model.predict_proba(x_imp)[0, 1])
    else:
        raw_pred = float(model.predict(x_imp)[0])
        score = float(np.clip(raw_pred, 0.0, 100.0)) if clip_regression else raw_pred

    if not include_shap:
        return score, []

    explanation = explainer(x_imp)
    vals = np.asarray(explanation.values, dtype=np.float64)
    if vals.ndim == 3:
        row_shap = vals[0, :, 1]
    elif vals.ndim == 2:
        row_shap = vals[0]
    else:
        row_shap = vals.reshape(-1)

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
                "shap_unit": shap_unit,
                "feature": col,
                "display_name": display_map.get(col, col),
                "feature_value": None if np.isnan(val) else round(val, 4),
                "shap_impact": round(sv, 6),
                "direction": "positive" if sv >= 0.0 else "negative",
            }
        )
    return score, drivers


def _merge_balanced_top_drivers(
    access_drivers: list[dict[str, Any]],
    green_drivers: list[dict[str, Any]],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Allocate balanced Axis 2 (3) + Axis 1 (2) slots so scale differences never drop either axis."""
    if not access_drivers and not green_drivers:
        return []
    green_quota = min(3, len(green_drivers))
    access_quota = min(top_k - green_quota, len(access_drivers))
    selected = list(green_drivers[:green_quota]) + list(access_drivers[:access_quota])
    if len(selected) < top_k:
        rem = list(green_drivers[green_quota:]) + list(access_drivers[access_quota:])
        selected.extend(rem[: top_k - len(selected)])
    return selected[:top_k]


def _resolve_axis2_causal_anchor(
    iso3: str,
    row_dict: dict[str, float],
    prior: dict[str, Any],
    eff_bundle: dict[str, Any],
) -> tuple[float | None, int | None, dict[str, float]]:
    """Resolve strictly prior-year (lag1_year < obs_year) Ember anchor within recency cap."""
    history_map = eff_bundle.get("country_causal_history")
    hist = history_map.get(iso3) if isinstance(history_map, dict) else None
    obs_year = int(round(_coerce_finite(row_dict.get("year"), 2025.0)))

    # v2.0 compact per-country historical Ember series: list[{year, score, renew}]
    if isinstance(hist, list) and hist:
        prior_entries = [
            e
            for e in hist
            if isinstance(e, dict)
            and e.get("year") is not None
            and e.get("score") is not None
            and int(e["year"]) < obs_year
        ]
        if prior_entries:
            prior_entries.sort(key=lambda e: int(e["year"]))
            latest = prior_entries[-1]
            lag_year = int(latest["year"])
            gap = obs_year - lag_year
            if 1 <= gap <= MAX_CAUSAL_ANCHOR_GAP_YEARS:
                anchor = _coerce_finite(latest.get("score"), float("nan"))
                if math.isfinite(anchor):
                    d1 = (
                        anchor - float(prior_entries[-2]["score"])
                        if len(prior_entries) >= 2
                        else float("nan")
                    )
                    d2 = (
                        anchor - float(prior_entries[-3]["score"])
                        if len(prior_entries) >= 3
                        else float("nan")
                    )
                    causal_row = dict(row_dict)
                    causal_row["lag1_efficiency_score"] = anchor
                    causal_row["lag1_efficiency_delta_1y"] = d1
                    causal_row["lag1_efficiency_delta_2y"] = d2
                    causal_row["lag1_ember_renewables_share_pct"] = _coerce_finite(
                        latest.get("renew"), float("nan")
                    )
                    causal_row["lag1_gap_years"] = float(gap)
                    return anchor, lag_year, causal_row
        return None, None, row_dict

    # Backward-compatible dict history (enforce strictly lag_year < obs_year and recency cap)
    if isinstance(hist, dict) and hist.get("lag1_efficiency_score") is not None:
        anchor = _coerce_finite(hist.get("lag1_efficiency_score"), float("nan"))
        lag_year_raw = hist.get("lag1_year")
        if math.isfinite(anchor) and lag_year_raw is not None:
            lag_year = int(lag_year_raw)
            gap = obs_year - lag_year
            if 1 <= gap <= MAX_CAUSAL_ANCHOR_GAP_YEARS:
                causal_row = dict(row_dict)
                causal_row["lag1_efficiency_score"] = anchor
                causal_row["lag1_efficiency_delta_1y"] = _coerce_finite(
                    hist.get("lag1_efficiency_delta_1y"), float("nan")
                )
                causal_row["lag1_efficiency_delta_2y"] = _coerce_finite(
                    hist.get("lag1_efficiency_delta_2y"), float("nan")
                )
                causal_row["lag1_ember_renewables_share_pct"] = _coerce_finite(
                    hist.get("lag1_ember_renewables_share_pct"), float("nan")
                )
                causal_row["lag1_gap_years"] = float(gap)
                return anchor, lag_year, causal_row

    # Quadrant JSON Ember fallback gated strictly on causality and recency (blocks 16y-stale ESH)
    ember_ci = _coerce_finite(prior.get("ext_ember_gco2_per_kwh"), float("nan"))
    ember_yr_raw = prior.get("ember_ci_source_year")
    if math.isfinite(ember_ci) and ember_yr_raw is not None:
        ember_yr = int(ember_yr_raw)
        gap = obs_year - ember_yr
        if 1 <= gap <= MAX_CAUSAL_ANCHOR_GAP_YEARS:
            anchor = float(np.clip(100.0 - ember_ci / 10.0, 0.0, 100.0))
            causal_row = dict(row_dict)
            causal_row["lag1_efficiency_score"] = anchor
            causal_row["lag1_efficiency_delta_1y"] = float("nan")
            causal_row["lag1_efficiency_delta_2y"] = float("nan")
            causal_row["lag1_ember_renewables_share_pct"] = _coerce_finite(
                prior.get("ext_ember_renewables_share_pct"), float("nan")
            )
            causal_row["lag1_gap_years"] = float(gap)
            return anchor, ember_yr, causal_row

    return None, None, row_dict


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
    calibration_method = "prior_fallback"
    axis2_scoring_path = "country_prior_fallback"
    axis2_anchor_year: int | None = None
    axis2_anchor_score: float | None = None
    axis2_residual_delta: float | None = None
    access_drivers: list[dict[str, Any]] = []
    green_drivers: list[dict[str, Any]] = []

    if live_models is not None:
        try:
            (inc_bundle, inc_explainer, _), (eff_bundle, eff_explainer, eff_cold_explainer) = (
                live_models
            )
            row_dict = _feature_row_dict(features, prior)

            # Axis 1: Calibrated LightGBM + exact TreeSHAP on underlying tree margins
            inc_display = dict(inc_bundle.get("display_names", ML_FEATURE_DISPLAY_NAMES))
            cal_model = inc_bundle.get("calibrated_model")
            macro_access_prob, access_drivers = _explain_pipeline_row(
                inc_bundle["pipeline"],
                list(inc_bundle["feature_names"]),
                inc_display,
                inc_explainer,
                row_dict,
                is_classifier=True,
                calibrated_model=cal_model,
                shap_unit="log_odds",
                include_shap=include_shap,
            )
            calibration_method = str(
                inc_bundle.get("calibration_method", "raw" if cal_model is None else "isotonic")
            )

            # Axis 2: Anchored Causal Residual XGBoost for tracked sovereigns, cold-start XGB for unseen
            eff_display = dict(eff_bundle.get("display_names", ML_FEATURE_DISPLAY_NAMES))
            if eff_bundle.get("prediction_mode") == "anchored_causal_residual":
                anchor, anchor_yr, causal_row = _resolve_axis2_causal_anchor(
                    iso3, row_dict, prior, eff_bundle
                )
                if anchor is not None:
                    pred_delta, green_drivers = _explain_pipeline_row(
                        eff_bundle["pipeline"],
                        list(eff_bundle["feature_names"]),
                        eff_display,
                        eff_explainer,
                        causal_row,
                        is_classifier=False,
                        clip_regression=False,
                        shap_unit="annual_delta_pts",
                        include_shap=include_shap,
                    )
                    macro_green_score = float(np.clip(anchor + pred_delta, 0.0, 100.0))
                    axis2_scoring_path = "anchored_causal_residual"
                    axis2_anchor_year = anchor_yr
                    axis2_anchor_score = round(anchor, 2)
                    axis2_residual_delta = round(pred_delta, 2)
                elif (
                    eff_bundle.get("cold_start_pipeline") is not None
                    and eff_cold_explainer is not None
                ):
                    macro_green_score, green_drivers = _explain_pipeline_row(
                        eff_bundle["cold_start_pipeline"],
                        list(eff_bundle["cold_start_feature_names"]),
                        eff_display,
                        eff_cold_explainer,
                        row_dict,
                        is_classifier=False,
                        clip_regression=True,
                        shap_unit="score_pts",
                        include_shap=include_shap,
                    )
                    axis2_scoring_path = "cold_start_macro_xgb"
                else:
                    macro_green_score = 60.0
                    green_drivers = []
                    axis2_scoring_path = "cold_start_default"
            else:
                # Backward-compatible direct v1.0 joblib scoring
                macro_green_score, green_drivers = _explain_pipeline_row(
                    eff_bundle["pipeline"],
                    list(eff_bundle["feature_names"]),
                    eff_display,
                    eff_explainer,
                    row_dict,
                    is_classifier=False,
                    clip_regression=True,
                    shap_unit="score_pts",
                    include_shap=include_shap,
                )
                axis2_scoring_path = "direct_legacy_xgb"

            combined_drivers = _merge_balanced_top_drivers(access_drivers, green_drivers, top_k=5)
            model_version = str(inc_bundle.get("model_version", "verigreen-ml-v2.0"))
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
        ember_ci_fb = _coerce_finite(prior.get("ext_ember_gco2_per_kwh"), float("nan"))
        if math.isfinite(ember_ci_fb):
            prior_green = float(np.clip(100.0 - ember_ci_fb / 10.0, 0.0, 100.0))
        else:
            raw_prior_green = prior.get("axis2_resource_efficiency_score")
            prior_green = _coerce_finite(raw_prior_green, 60.0)
        prior_access = _coerce_finite(raw_prior_access, 50.0) / 100.0
        macro_access_prob = float(np.clip(prior_access, 0.0, 0.98))
        macro_green_score = float(np.clip(prior_green, 0.0, 100.0))
        combined_drivers = [
            {
                "axis": "resource_efficiency",
                "driver_method": "prior_heuristic",
                "shap_unit": "prior_heuristic",
                "feature": "claimed_solar_share_pct",
                "display_name": "Verified Clean Energy Share (%)",
                "feature_value": round(solar_pct, 2),
                "shap_impact": round(solar_pct / 200.0, 4),
                "direction": "positive" if solar_pct >= 20.0 else "negative",
            },
            {
                "axis": "financial_access",
                "driver_method": "prior_heuristic",
                "shap_unit": "prior_heuristic",
                "feature": "energy_intensity_ratio",
                "display_name": "Energy Spend to Monthly Revenue Ratio",
                "feature_value": round(energy_ratio, 4),
                "shap_impact": round(0.15 - energy_ratio, 4),
                "direction": "positive" if energy_ratio <= 0.15 else "negative",
            },
            {
                "axis": "financial_access",
                "driver_method": "prior_heuristic",
                "shap_unit": "prior_heuristic",
                "feature": "wb_private_credit_pct_gdp",
                "display_name": ML_FEATURE_DISPLAY_NAMES["wb_private_credit_pct_gdp"],
                "feature_value": prior.get("wb_private_credit_pct_gdp"),
                "shap_impact": 0.08,
                "direction": "positive",
            },
        ]
        access_drivers = [d for d in combined_drivers if d["axis"] == "financial_access"]
        green_drivers = [d for d in combined_drivers if d["axis"] == "resource_efficiency"]
        model_version = "verigreen-prior-fallback-v2.0"
        scoring_mode = "country_prior_fallback"
        driver_method = "prior_heuristic"
        calibration_method = "prior_fallback"
        axis2_scoring_path = "country_prior_fallback"
        axis2_anchor_year = (
            int(prior["ember_ci_source_year"])
            if prior.get("ember_ci_source_year") is not None
            else None
        )
        axis2_anchor_score = round(macro_green_score, 2)
        axis2_residual_delta = 0.0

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
        "calibration_method": calibration_method,
        "axis2_scoring_path": axis2_scoring_path,
        "axis2_anchor_year": axis2_anchor_year,
        "axis2_anchor_score": axis2_anchor_score,
        "axis2_residual_delta": axis2_residual_delta,
        "borrower_adjustment": {
            "borrower_green_component": round(borrower_green_component, 2),
            "borrower_access_bonus": round(borrower_access_bonus, 4),
            "energy_intensity_ratio": round(energy_ratio, 4),
        },
        "driver_method": driver_method,
        "top_5_shap_drivers": combined_drivers,
        "axis1_top_drivers": access_drivers,
        "axis2_top_drivers": green_drivers,
        "model_version": model_version,
        "scoring_mode": scoring_mode,
        "latency_ms": latency_ms,
    }
