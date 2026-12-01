"""Dual-axis classical ML trainer, OOF isotonic calibration, causal residual boosting, and SHAP."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import polars as pl
import shap
from lightgbm import LGBMClassifier
from numpy.typing import NDArray
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    matthews_corrcoef,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import GroupKFold, KFold, StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

from verigreen_domain.schemas import TEAM_AUTHORS, validate_required_columns
from verigreen_pipeline.ml.features import (
    AXIS1_ALL_FEATURES,
    AXIS1_CORE_FEATURES,
    AXIS1_FORBIDDEN_LEAKAGE_COLS,
    AXIS2_ALL_FEATURES,
    AXIS2_CAUSAL_ALL_FEATURES,
    AXIS2_CAUSAL_CORE_FEATURES,
    AXIS2_CORE_FEATURES,
    AXIS2_FORBIDDEN_LEAKAGE_COLS,
    FEATURE_DISPLAY_NAMES,
    assert_no_target_leakage,
)

AUTHOR_NAME = TEAM_AUTHORS
MODEL_VERSION = "verigreen-ml-v2.0"
SHAP_ADDITIVITY_TOL = 1e-4
MAX_CAUSAL_ANCHOR_GAP_YEARS = 4
AFRICA_SHOWCASE_ISO3: tuple[str, ...] = ("KEN", "NGA", "UGA", "ETH", "ZAF", "GHA")


def _build_axis1_pipeline() -> Pipeline:
    """Base LightGBM classifier for Axis 1 Financial Readiness (wrapped in OOF calibration)."""
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            (
                "model",
                LGBMClassifier(
                    n_estimators=120,
                    learning_rate=0.05,
                    num_leaves=15,
                    min_child_samples=10,
                    n_jobs=1,
                    random_state=42,
                    verbosity=-1,
                ),
            ),
        ]
    )


def _build_axis2_residual_pipeline() -> Pipeline:
    """Regularized Huber-loss XGBRegressor predicting causal annual efficiency transition deltas."""
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            (
                "model",
                XGBRegressor(
                    objective="reg:pseudohubererror",
                    huber_slope=2.5,
                    n_estimators=100,
                    learning_rate=0.03,
                    max_depth=3,
                    min_child_weight=20,
                    subsample=0.8,
                    colsample_bytree=0.8,
                    reg_alpha=2.0,
                    reg_lambda=10.0,
                    n_jobs=1,
                    random_state=42,
                    verbosity=0,
                ),
            ),
        ]
    )


def _build_axis2_cold_start_pipeline() -> Pipeline:
    """Strongly regularized XGBRegressor for true cold-start unseen countries (zero Ember history)."""
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            (
                "model",
                XGBRegressor(
                    n_estimators=80,
                    learning_rate=0.03,
                    max_depth=3,
                    min_child_weight=30,
                    subsample=0.75,
                    colsample_bytree=0.75,
                    reg_alpha=5.0,
                    reg_lambda=25.0,
                    n_jobs=1,
                    random_state=42,
                    verbosity=0,
                ),
            ),
        ]
    )


def _to_feature_matrix(df: pl.DataFrame, feature_cols: tuple[str, ...]) -> NDArray[np.float64]:
    validate_required_columns(df.columns, feature_cols, "ml_feature_panel")
    return (
        df.select([pl.col(col).cast(pl.Float64, strict=False) for col in feature_cols])
        .to_numpy()
        .astype(np.float64)
    )


def _compute_ece_mce(
    y_true: NDArray[np.int64],
    y_prob: NDArray[np.float64],
    *,
    n_bins: int = 10,
) -> tuple[float, float]:
    """Compute Expected Calibration Error (ECE) and Max Calibration Error (MCE)."""
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    n = len(y_true)
    if n == 0:
        return 0.0, 0.0
    ece = 0.0
    mce = 0.0
    probs = np.clip(y_prob, 0.0, 1.0)
    for idx in range(n_bins):
        low = float(edges[idx])
        high = float(edges[idx + 1])
        mask = (probs >= low) & (probs <= high if idx == n_bins - 1 else probs < high)
        cnt = int(np.sum(mask))
        if cnt == 0:
            continue
        gap = abs(float(np.mean(y_true[mask])) - float(np.mean(probs[mask])))
        ece += (cnt / n) * gap
        mce = max(mce, gap)
    return round(float(ece), 4), round(float(mce), 4)


def _fit_calibrated_axis1(
    x_tr: NDArray[np.float64],
    y_tr: NDArray[np.int64],
    g_tr: NDArray[Any],
    *,
    use_group_cv: bool,
) -> tuple[CalibratedClassifierCV | Pipeline, str]:
    """Fit nested out-of-fold Isotonic-calibrated LightGBM strictly on training data."""
    min_class = int(min(np.sum(y_tr == 0), np.sum(y_tr == 1)))
    unique_groups = len(set(g_tr.tolist()))
    if min_class < 2 or (use_group_cv and unique_groups < 2):
        return _build_axis1_pipeline().fit(x_tr, y_tr), "raw_fallback_small_fold"

    n_inner = min(3, min_class, unique_groups if use_group_cv else len(y_tr))
    if n_inner < 2:
        return _build_axis1_pipeline().fit(x_tr, y_tr), "raw_fallback_small_fold"

    if use_group_cv:
        inner_splits = list(StratifiedGroupKFold(n_splits=n_inner).split(x_tr, y_tr, g_tr))
        _verify_group_isolation(g_tr, inner_splits)
    else:
        inner_splits = list(
            StratifiedKFold(n_splits=n_inner, shuffle=True, random_state=42).split(x_tr, y_tr)
        )

    # Ensure every inner training AND calibration/validation fold retains both classes
    if any(
        len(np.unique(y_tr[itr])) < 2 or len(np.unique(y_tr[iva])) < 2 for itr, iva in inner_splits
    ):
        return _build_axis1_pipeline().fit(x_tr, y_tr), "raw_fallback_small_fold"

    cal = CalibratedClassifierCV(
        _build_axis1_pipeline(),
        method="isotonic",
        cv=inner_splits,
        ensemble=True,
    )
    cal.fit(x_tr, y_tr)
    return cal, "isotonic_group_cv_ensemble" if use_group_cv else "isotonic_cv_ensemble"


def _extract_tree_shap(
    fitted_pipeline: Pipeline,
    x_raw: NDArray[np.float64],
    *,
    is_classifier: bool,
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    imputer: SimpleImputer = fitted_pipeline.named_steps["imputer"]
    model = fitted_pipeline.named_steps["model"]
    x_imp = np.asarray(imputer.transform(x_raw), dtype=np.float64)
    explainer = shap.TreeExplainer(model)
    explanation = explainer(x_imp)
    values = np.asarray(explanation.values, dtype=np.float64)
    base = np.asarray(explanation.base_values, dtype=np.float64)

    if values.ndim == 3:
        shap_vals = values[:, :, 1]
        base_vals = base[:, 1] if base.ndim == 2 else np.broadcast_to(base, (len(x_imp),))
    else:
        shap_vals = values
        base_vals = np.broadcast_to(base.reshape(-1), (len(x_imp),))

    if is_classifier:
        margins = np.asarray(model.predict(x_imp, raw_score=True), dtype=np.float64).reshape(-1)
    else:
        margins = np.asarray(model.predict(x_imp, output_margin=True), dtype=np.float64).reshape(-1)

    max_err = float(np.max(np.abs(shap_vals.sum(axis=1) + base_vals - margins)))
    if max_err >= SHAP_ADDITIVITY_TOL:
        raise AssertionError(
            f"SHAP additivity check failed ({max_err:.6g} >= {SHAP_ADDITIVITY_TOL})"
        )
    return shap_vals, base_vals, max_err


def _verify_group_isolation(
    groups: NDArray[Any],
    splits: list[tuple[NDArray[np.intp], NDArray[np.intp]]],
) -> None:
    for tr_idx, va_idx in splits:
        overlap = set(groups[tr_idx]).intersection(set(groups[va_idx]))
        if overlap:
            raise AssertionError(f"Group leakage across CV fold: {sorted(overlap)[:5]}")


def _build_axis2_causal_panel(df: pl.DataFrame) -> pl.DataFrame:
    """Create exact-year Ember panel with strictly causal t-1/t-2 lags (lag_year < year)."""
    exact = (
        df.filter(
            pl.col("ext_ember_gco2_per_kwh").is_not_null()
            & (pl.col("ember_ci_source_year") == pl.col("year"))
        )
        .sort(["iso3", "year"])
        .with_columns(
            (100.0 - pl.col("ext_ember_gco2_per_kwh").cast(pl.Float64) / 10.0)
            .clip(0.0, 100.0)
            .alias("target_efficiency_score")
        )
    )
    lagged = exact.with_columns(
        pl.col("target_efficiency_score").shift(1).over("iso3").alias("lag1_efficiency_score"),
        pl.col("target_efficiency_score").shift(2).over("iso3").alias("lag2_efficiency_score"),
        pl.col("target_efficiency_score").shift(3).over("iso3").alias("lag3_efficiency_score"),
        pl.col("year").shift(1).over("iso3").alias("lag1_year"),
        pl.col("ext_ember_renewables_share_pct")
        .cast(pl.Float64)
        .shift(1)
        .over("iso3")
        .alias("lag1_ember_renewables_share_pct"),
    ).with_columns(
        (pl.col("lag1_efficiency_score") - pl.col("lag2_efficiency_score")).alias(
            "lag1_efficiency_delta_1y"
        ),
        (pl.col("lag1_efficiency_score") - pl.col("lag3_efficiency_score")).alias(
            "lag1_efficiency_delta_2y"
        ),
        (pl.col("year") - pl.col("lag1_year")).cast(pl.Float64).alias("lag1_gap_years"),
    )

    bad_lags = lagged.filter(
        pl.col("lag1_year").is_not_null() & (pl.col("lag1_year") >= pl.col("year"))
    )
    if bad_lags.height > 0:
        raise AssertionError(
            f"Causal lag ordering violation on {bad_lags.height} rows (lag1_year >= year)."
        )
    return lagged


def _extract_country_causal_history(
    axis2_causal_df: pl.DataFrame,
) -> dict[str, list[dict[str, Any]]]:
    """Precompute each country's sorted historical Ember observations for strictly causal lookups."""
    history: dict[str, list[dict[str, Any]]] = {}
    for iso_tuple, grp in axis2_causal_df.sort(["iso3", "year"]).group_by(
        "iso3", maintain_order=True
    ):
        iso = str(iso_tuple[0]).strip().upper()
        scores = grp["target_efficiency_score"].to_list()
        years = grp["year"].to_list()
        renews = grp["ext_ember_renewables_share_pct"].cast(pl.Float64).to_list()
        entries: list[dict[str, Any]] = []
        for yr, sc, rn in zip(years, scores, renews, strict=True):
            if sc is None or not math.isfinite(float(sc)):
                continue
            entries.append(
                {
                    "year": int(yr),
                    "score": round(float(sc), 4),
                    "renew": None
                    if (rn is None or not math.isfinite(float(rn)))
                    else round(float(rn), 4),
                }
            )
        if entries:
            history[iso] = entries
    return history


def _resolve_causal_lags_for_year(
    series: list[dict[str, Any]] | None,
    obs_year: int,
    *,
    max_gap_years: int = MAX_CAUSAL_ANCHOR_GAP_YEARS,
) -> dict[str, float | int | None] | None:
    """Resolve strictly prior-year (entry.year < obs_year) causal Ember lags within recency cap."""
    if not series:
        return None
    prior = [e for e in series if int(e["year"]) < obs_year]
    if not prior:
        return None
    latest = prior[-1]
    gap = obs_year - int(latest["year"])
    if gap < 1 or gap > max_gap_years:
        return None
    anchor = float(latest["score"])
    delta_1y = round(anchor - float(prior[-2]["score"]), 4) if len(prior) >= 2 else None
    delta_2y = round(anchor - float(prior[-3]["score"]), 4) if len(prior) >= 3 else None
    return {
        "lag1_efficiency_score": round(anchor, 4),
        "lag1_efficiency_delta_1y": delta_1y,
        "lag1_efficiency_delta_2y": delta_2y,
        "lag1_ember_renewables_share_pct": latest.get("renew"),
        "lag1_gap_years": float(gap),
        "lag1_year": int(latest["year"]),
    }


def _eval_axis1_cv(
    x_mat: NDArray[np.float64],
    y_vec: NDArray[np.int64],
    groups: NDArray[Any],
    *,
    use_group_cv: bool,
    compute_shap: bool = False,
) -> dict[str, Any]:
    if len(y_vec) < 2:
        raise ValueError("Axis 1 training requires at least 2 observations.")
    unique_groups = len(set(groups.tolist()))
    min_class = int(min(np.sum(y_vec == 0), np.sum(y_vec == 1)))
    if min_class < 2:
        raise ValueError("Axis 1 training requires at least 2 samples in each class.")
    if use_group_cv and unique_groups < 2:
        raise ValueError("Axis 1 StratifiedGroupKFold requires at least 2 unique country groups.")
    n_splits = max(2, min(5, unique_groups if use_group_cv else len(y_vec), min_class))

    if use_group_cv:
        splitter = StratifiedGroupKFold(n_splits=n_splits)
        splits = list(splitter.split(x_mat, y_vec, groups))
        _verify_group_isolation(groups, splits)
    else:
        splitter_std = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        splits = list(splitter_std.split(x_mat, y_vec))

    oof_prob = np.zeros(len(y_vec), dtype=np.float64)
    oof_raw_prob = np.zeros(len(y_vec), dtype=np.float64)
    oof_shap = np.zeros_like(x_mat) if compute_shap else None
    max_shap_err = 0.0
    fold_cal_methods: set[str] = set()

    for tr_idx, va_idx in splits:
        # Raw fold pipeline for exact additive TreeSHAP and uncalibrated comparison
        pipe = _build_axis1_pipeline()
        pipe.fit(x_mat[tr_idx], y_vec[tr_idx])
        model = pipe.named_steps["model"]
        classes = list(getattr(model, "classes_", [0, 1]))
        proba_mat = np.asarray(pipe.predict_proba(x_mat[va_idx]), dtype=np.float64)
        raw_probs = (
            proba_mat[:, classes.index(1)] if 1 in classes else np.zeros(len(va_idx), dtype=float)
        )
        oof_raw_prob[va_idx] = raw_probs

        # Nested leak-free Isotonic calibration strictly inside the outer training fold
        cal_est, fold_cal_method = _fit_calibrated_axis1(
            x_mat[tr_idx], y_vec[tr_idx], groups[tr_idx], use_group_cv=use_group_cv
        )
        fold_cal_methods.add(fold_cal_method)
        cal_classes = list(getattr(cal_est, "classes_", [0, 1]))
        cal_mat = np.asarray(cal_est.predict_proba(x_mat[va_idx]), dtype=np.float64)
        cal_probs = (
            cal_mat[:, cal_classes.index(1)]
            if 1 in cal_classes
            else np.zeros(len(va_idx), dtype=float)
        )
        oof_prob[va_idx] = np.clip(cal_probs, 0.0, 1.0)

        if compute_shap and oof_shap is not None:
            fold_shap, _, fold_err = _extract_tree_shap(pipe, x_mat[va_idx], is_classifier=True)
            oof_shap[va_idx] = fold_shap
            max_shap_err = max(max_shap_err, fold_err)

    if len(fold_cal_methods) == 1:
        cal_method = next(iter(fold_cal_methods))
    elif "raw_fallback_small_fold" in fold_cal_methods:
        cal_method = "mixed_with_raw_fallback"
    else:
        cal_method = sorted(fold_cal_methods)[0]

    oof_pred = (oof_prob >= 0.5).astype(int)
    ece_10, mce_10 = _compute_ece_mce(y_vec, oof_prob, n_bins=10)
    raw_ece_10, _ = _compute_ece_mce(y_vec, oof_raw_prob, n_bins=10)
    return {
        "n_rows": int(len(y_vec)),
        "n_splits": int(n_splits),
        "positive_rate": round(float(np.mean(y_vec)), 4),
        "roc_auc": round(float(roc_auc_score(y_vec, oof_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_vec, oof_prob)), 4),
        "f1": round(float(f1_score(y_vec, oof_pred)), 4),
        "mcc": round(float(matthews_corrcoef(y_vec, oof_pred)), 4),
        "accuracy": round(float(accuracy_score(y_vec, oof_pred)), 4),
        "brier_score": round(float(brier_score_loss(y_vec, oof_prob)), 4),
        "ece_10": ece_10,
        "mce_10": mce_10,
        "raw_brier_score": round(float(brier_score_loss(y_vec, oof_raw_prob)), 4),
        "raw_ece_10": raw_ece_10,
        "calibration_method": cal_method,
        "oof_prob": oof_prob,
        "oof_raw_prob": oof_raw_prob,
        "oof_shap": oof_shap,
        "max_shap_additivity_error": max_shap_err,
    }


def _eval_axis2_cv(
    x_mat: NDArray[np.float64],
    y_vec: NDArray[np.float64],
    groups: NDArray[Any],
    *,
    use_group_cv: bool,
    compute_shap: bool = False,
) -> dict[str, Any]:
    """Evaluate regularized cold-start Axis 2 regressor (zero Ember history)."""
    if len(y_vec) < 2:
        raise ValueError("Axis 2 training requires at least 2 observations.")
    unique_groups = len(set(groups.tolist()))
    if use_group_cv and unique_groups < 2:
        raise ValueError("Axis 2 GroupKFold requires at least 2 unique country groups.")
    n_splits = max(2, min(5, unique_groups if use_group_cv else len(y_vec)))

    if use_group_cv:
        splitter = GroupKFold(n_splits=n_splits)
        splits = list(splitter.split(x_mat, y_vec, groups))
        _verify_group_isolation(groups, splits)
    else:
        splitter_std = KFold(n_splits=n_splits, shuffle=True, random_state=42)
        splits = list(splitter_std.split(x_mat))

    oof_pred = np.zeros(len(y_vec), dtype=np.float64)
    oof_mean_floor = np.zeros(len(y_vec), dtype=np.float64)
    oof_shap = np.zeros_like(x_mat) if compute_shap else None
    max_shap_err = 0.0

    for tr_idx, va_idx in splits:
        oof_mean_floor[va_idx] = float(np.mean(y_vec[tr_idx]))
        pipe = _build_axis2_cold_start_pipeline()
        pipe.fit(x_mat[tr_idx], y_vec[tr_idx])
        preds = np.clip(np.asarray(pipe.predict(x_mat[va_idx]), dtype=np.float64), 0.0, 100.0)
        oof_pred[va_idx] = preds
        if compute_shap and oof_shap is not None:
            fold_shap, _, fold_err = _extract_tree_shap(pipe, x_mat[va_idx], is_classifier=False)
            oof_shap[va_idx] = fold_shap
            max_shap_err = max(max_shap_err, fold_err)

    mae = float(mean_absolute_error(y_vec, oof_pred))
    rmse = float(root_mean_squared_error(y_vec, oof_pred))
    return {
        "n_rows": int(len(y_vec)),
        "n_splits": int(n_splits),
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "rmse_mae_ratio": round(rmse / mae, 4) if mae > 0.0 else 0.0,
        "r2": round(float(r2_score(y_vec, oof_pred)), 4),
        "mean_signed_bias": round(float(np.mean(oof_pred - y_vec)), 4),
        "mean_floor_mae": round(float(mean_absolute_error(y_vec, oof_mean_floor)), 4),
        "mean_floor_rmse": round(float(root_mean_squared_error(y_vec, oof_mean_floor)), 4),
        "oof_pred": oof_pred,
        "oof_shap": oof_shap,
        "max_shap_additivity_error": max_shap_err,
    }


def _eval_axis2_residual_cv(
    x_mat: NDArray[np.float64],
    y_vec: NDArray[np.float64],
    anchor_vec: NDArray[np.float64],
    groups: NDArray[Any],
    *,
    use_group_cv: bool,
    compute_shap: bool = False,
) -> dict[str, Any]:
    """Evaluate Anchored Causal Residual Huber XGBRegressor against persistence baseline."""
    if len(y_vec) < 2:
        raise ValueError("Axis 2 residual training requires at least 2 observations.")
    unique_groups = len(set(groups.tolist()))
    if use_group_cv and unique_groups < 2:
        raise ValueError("Axis 2 residual GroupKFold requires at least 2 unique country groups.")
    n_splits = max(2, min(5, unique_groups if use_group_cv else len(y_vec)))

    if use_group_cv:
        splitter = GroupKFold(n_splits=n_splits)
        splits = list(splitter.split(x_mat, y_vec, groups))
        _verify_group_isolation(groups, splits)
    else:
        splitter_std = KFold(n_splits=n_splits, shuffle=True, random_state=42)
        splits = list(splitter_std.split(x_mat))

    delta_vec = y_vec - anchor_vec
    oof_pred = np.zeros(len(y_vec), dtype=np.float64)
    oof_shap = np.zeros_like(x_mat) if compute_shap else None
    max_shap_err = 0.0

    for tr_idx, va_idx in splits:
        pipe = _build_axis2_residual_pipeline()
        pipe.fit(x_mat[tr_idx], delta_vec[tr_idx])
        pred_delta = np.asarray(pipe.predict(x_mat[va_idx]), dtype=np.float64)
        oof_pred[va_idx] = np.clip(anchor_vec[va_idx] + pred_delta, 0.0, 100.0)
        if compute_shap and oof_shap is not None:
            fold_shap, _, fold_err = _extract_tree_shap(pipe, x_mat[va_idx], is_classifier=False)
            oof_shap[va_idx] = fold_shap
            max_shap_err = max(max_shap_err, fold_err)

    mae = float(mean_absolute_error(y_vec, oof_pred))
    rmse = float(root_mean_squared_error(y_vec, oof_pred))
    pers_mae = float(mean_absolute_error(y_vec, anchor_vec))
    pers_rmse = float(root_mean_squared_error(y_vec, anchor_vec))
    pers_r2 = float(r2_score(y_vec, anchor_vec))
    return {
        "n_rows": int(len(y_vec)),
        "n_splits": int(n_splits),
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "rmse_mae_ratio": round(rmse / mae, 4) if mae > 0.0 else 0.0,
        "r2": round(float(r2_score(y_vec, oof_pred)), 4),
        "mean_signed_bias": round(float(np.mean(oof_pred - y_vec)), 4),
        "implied_apr_mae_bps": round(0.7 * mae * 10.0, 2),
        "persistence_mae": round(pers_mae, 4),
        "persistence_rmse": round(pers_rmse, 4),
        "persistence_r2": round(pers_r2, 4),
        "persistence_bias": round(float(np.mean(anchor_vec - y_vec)), 4),
        "delta_mae_vs_persistence": round(mae - pers_mae, 4),
        "delta_rmse_vs_persistence": round(rmse - pers_rmse, 4),
        "oof_pred": oof_pred,
        "oof_shap": oof_shap,
        "max_shap_additivity_error": max_shap_err,
    }


def _eval_axis2_temporal_holdout(
    axis2_causal_df: pl.DataFrame,
    *,
    cutoff_year: int = 2022,
) -> dict[str, Any] | None:
    """Evaluate strict forward-in-time holdout (train <= cutoff, test > cutoff)."""
    lagged = axis2_causal_df.filter(pl.col("lag1_efficiency_score").is_not_null())
    tr_df = lagged.filter(pl.col("year") <= cutoff_year)
    va_df = lagged.filter(pl.col("year") > cutoff_year)
    if tr_df.height < 10 or va_df.height < 5:
        return None

    x_tr = _to_feature_matrix(tr_df, AXIS2_CAUSAL_ALL_FEATURES)
    y_tr = tr_df["target_efficiency_score"].to_numpy()
    anc_tr = tr_df["lag1_efficiency_score"].to_numpy()

    x_va = _to_feature_matrix(va_df, AXIS2_CAUSAL_ALL_FEATURES)
    y_va = va_df["target_efficiency_score"].to_numpy()
    anc_va = va_df["lag1_efficiency_score"].to_numpy()

    pipe = _build_axis2_residual_pipeline().fit(x_tr, y_tr - anc_tr)
    pred_1step = np.clip(anc_va + np.asarray(pipe.predict(x_va), dtype=np.float64), 0.0, 100.0)

    # Also evaluate single-step residual drift from an Ember anchor frozen strictly at <= cutoff_year
    frozen_hist = _extract_country_causal_history(
        axis2_causal_df.filter(pl.col("year") <= cutoff_year)
    )
    tr_mean = float(np.mean(y_tr))
    iso_va = va_df["iso3"].to_list()
    yr_va = va_df["year"].to_list()

    anc_frozen_list: list[float] = []
    d1_frozen_list: list[float | None] = []
    d2_frozen_list: list[float | None] = []
    rn_frozen_list: list[float | None] = []
    gap_frozen_list: list[float] = []
    for iso_raw, yr in zip(iso_va, yr_va, strict=True):
        iso_key = str(iso_raw).strip().upper()
        resolved = _resolve_causal_lags_for_year(
            frozen_hist.get(iso_key), int(yr), max_gap_years=10
        )
        if resolved is not None:
            anc_frozen_list.append(float(resolved["lag1_efficiency_score"]))  # type: ignore[arg-type]
            d1_frozen_list.append(resolved["lag1_efficiency_delta_1y"])  # type: ignore[arg-type]
            d2_frozen_list.append(resolved["lag1_efficiency_delta_2y"])  # type: ignore[arg-type]
            rn_frozen_list.append(resolved["lag1_ember_renewables_share_pct"])  # type: ignore[arg-type]
            gap_frozen_list.append(float(resolved["lag1_gap_years"]))  # type: ignore[arg-type]
        else:
            anc_frozen_list.append(tr_mean)
            d1_frozen_list.append(None)
            d2_frozen_list.append(None)
            rn_frozen_list.append(None)
            gap_frozen_list.append(float(max(1, int(yr) - cutoff_year)))

    anc_frozen = np.asarray(anc_frozen_list, dtype=np.float64)
    va_frozen_df = va_df.with_columns(
        pl.Series("lag1_efficiency_score", anc_frozen),
        pl.Series("lag1_efficiency_delta_1y", d1_frozen_list, dtype=pl.Float64),
        pl.Series("lag1_efficiency_delta_2y", d2_frozen_list, dtype=pl.Float64),
        pl.Series("lag1_ember_renewables_share_pct", rn_frozen_list, dtype=pl.Float64),
        pl.Series("lag1_gap_years", gap_frozen_list, dtype=pl.Float64),
    )
    x_va_frozen = _to_feature_matrix(va_frozen_df, AXIS2_CAUSAL_ALL_FEATURES)
    pred_frozen = np.clip(
        anc_frozen + np.asarray(pipe.predict(x_va_frozen), dtype=np.float64),
        0.0,
        100.0,
    )

    def _pack(yt: NDArray[np.float64], yh: NDArray[np.float64]) -> dict[str, Any]:
        mae = float(mean_absolute_error(yt, yh))
        rmse = float(root_mean_squared_error(yt, yh))
        return {
            "n_rows": int(len(yt)),
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2": round(float(r2_score(yt, yh)), 4),
            "mean_signed_bias": round(float(np.mean(yh - yt)), 4),
            "implied_apr_mae_bps": round(0.7 * mae * 10.0, 2),
        }

    return {
        "cutoff_year": cutoff_year,
        "train_rows": int(tr_df.height),
        "test_rows": int(va_df.height),
        "test_countries": int(va_df["iso3"].n_unique()),
        "underpowered_lt_500": bool(va_df.height < 500),
        "persistence_1step": _pack(y_va, anc_va),
        "anchored_residual_1step": _pack(y_va, pred_1step),
        "persistence_frozen_cutoff": _pack(y_va, anc_frozen),
        "anchored_residual_frozen_cutoff": _pack(y_va, pred_frozen),
    }


def _strip_arrays(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        k: v
        for k, v in metrics.items()
        if k not in {"oof_prob", "oof_raw_prob", "oof_pred", "oof_shap"}
    }


def _compute_calibration_bins(
    y_true: NDArray[np.int64],
    y_prob: NDArray[np.float64],
    *,
    n_bins: int = 5,
) -> list[dict[str, Any]]:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: list[dict[str, Any]] = []
    probs = np.clip(y_prob, 0.0, 1.0)
    for idx in range(n_bins):
        low = float(edges[idx])
        high = float(edges[idx + 1])
        mask = (probs >= low) & (probs <= high if idx == n_bins - 1 else probs < high)
        count = int(np.sum(mask))
        bins.append(
            {
                "bin_lower": round(low, 2),
                "bin_upper": round(high, 2),
                "count": count,
                "mean_predicted_prob": round(float(np.mean(probs[mask])), 4) if count else None,
                "fraction_positive": round(float(np.mean(y_true[mask])), 4) if count else None,
            }
        )
    return bins


def _compute_subgroup_fairness(
    df: pl.DataFrame,
    y_true: NDArray[np.int64],
    y_prob: NDArray[np.float64],
) -> dict[str, Any]:
    is_africa = df["is_africa"].fill_null(False).to_numpy().astype(bool)
    gdp_col = df["wb_gdp_per_capita_usd"].cast(pl.Float64).to_numpy()
    valid_gdp = gdp_col[~np.isnan(gdp_col)]
    median_gdp = float(np.median(valid_gdp)) if valid_gdp.size else 0.0
    lower_income = np.where(np.isnan(gdp_col), False, gdp_col < median_gdp)
    higher_income = np.where(np.isnan(gdp_col), False, gdp_col >= median_gdp)

    masks: dict[str, NDArray[np.bool_]] = {
        "africa": is_africa,
        "non_africa": ~is_africa,
        "lower_income": lower_income,
        "higher_income": higher_income,
    }
    subgroups: dict[str, dict[str, Any]] = {}
    for name, mask in masks.items():
        n = int(np.sum(mask))
        if n == 0:
            subgroups[name] = {
                "n": 0,
                "positive_rate": None,
                "predicted_positive_rate": None,
                "roc_auc": None,
                "pr_auc": None,
                "brier_score": None,
                "ece_10": None,
            }
            continue
        ys = y_true[mask]
        ps = y_prob[mask]
        single_class = len(np.unique(ys)) < 2
        ece_s, _ = _compute_ece_mce(ys, ps, n_bins=10)
        subgroups[name] = {
            "n": n,
            "positive_rate": round(float(np.mean(ys)), 4),
            "predicted_positive_rate": round(float(np.mean(ps >= 0.5)), 4),
            "roc_auc": None if single_class else round(float(roc_auc_score(ys, ps)), 4),
            "pr_auc": None if single_class else round(float(average_precision_score(ys, ps)), 4),
            "brier_score": round(float(brier_score_loss(ys, ps)), 4),
            "ece_10": ece_s,
        }

    def _gap(a: str, b: str) -> float | None:
        pa = subgroups[a]["predicted_positive_rate"]
        pb = subgroups[b]["predicted_positive_rate"]
        if pa is None or pb is None:
            return None
        return round(float(pa - pb), 4)

    return {
        "median_gdp_per_capita_usd": round(median_gdp, 2),
        "subgroups": subgroups,
        "demographic_parity_gap_africa_minus_non_africa": _gap("africa", "non_africa"),
        "demographic_parity_gap_lower_minus_higher_income": _gap("lower_income", "higher_income"),
    }


def _global_shap_ranking(
    feature_cols: tuple[str, ...],
    oof_shap: NDArray[np.float64],
) -> list[dict[str, Any]]:
    mean_abs = np.mean(np.abs(oof_shap), axis=0)
    order = np.argsort(-mean_abs)
    return [
        {
            "feature": feature_cols[int(i)],
            "display_name": FEATURE_DISPLAY_NAMES.get(feature_cols[int(i)], feature_cols[int(i)]),
            "mean_abs_shap": round(float(mean_abs[int(i)]), 6),
        }
        for i in order
    ]


def _top_local_drivers(
    feature_cols: tuple[str, ...],
    x_row: NDArray[np.float64],
    shap_row: NDArray[np.float64],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    order = np.argsort(-np.abs(shap_row))[:top_k]
    out: list[dict[str, Any]] = []
    for idx in order:
        col = feature_cols[int(idx)]
        val = float(x_row[int(idx)])
        sv = float(shap_row[int(idx)])
        out.append(
            {
                "feature": col,
                "display_name": FEATURE_DISPLAY_NAMES.get(col, col),
                "feature_value": None if np.isnan(val) else round(val, 4),
                "shap_impact": round(sv, 6),
                "direction": "positive" if sv >= 0.0 else "negative",
            }
        )
    return out


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _update_data_manifest(root: Path, paths: tuple[Path, ...]) -> None:
    manifest_path = root / "data" / "DATA_MANIFEST.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {"schema_version": "1.0", "author": AUTHOR_NAME, "artifacts": []}

    artifacts: list[dict[str, Any]] = manifest.setdefault("artifacts", [])
    by_path = {entry["path"]: entry for entry in artifacts if isinstance(entry, dict)}
    for p in paths:
        rel = p.relative_to(root).as_posix()
        by_path[rel] = {
            "path": rel,
            "sha256": _sha256_file(p),
            "size_bytes": p.stat().st_size,
        }
    manifest["artifacts"] = list(by_path.values())
    manifest["generated_utc"] = datetime.now(UTC).isoformat()
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def train_dual_axis_models(
    root: Path | None = None,
    panel_df: pl.DataFrame | None = None,
) -> dict[str, Any]:
    """Train calibrated Axis 1 LightGBM and Anchored Causal Residual Axis 2 XGBoost pipelines."""
    repo_root = (root or Path.cwd()).resolve()
    gold_panel_path = repo_root / "data" / "gold" / "macro_green_finance_panel.parquet"
    df = panel_df if panel_df is not None else pl.read_parquet(gold_panel_path)
    validate_required_columns(
        df.columns,
        (
            "iso3",
            "country_name",
            "year",
            "is_africa",
            "source_baseline_findex_account_pct",
            "ext_ember_gco2_per_kwh",
            "ember_ci_source_year",
        ),
        "gold_panel",
    )

    assert_no_target_leakage(AXIS1_CORE_FEATURES, AXIS1_FORBIDDEN_LEAKAGE_COLS, "axis1_core")
    assert_no_target_leakage(AXIS1_ALL_FEATURES, AXIS1_FORBIDDEN_LEAKAGE_COLS, "axis1_enriched")
    assert_no_target_leakage(AXIS2_CORE_FEATURES, AXIS2_FORBIDDEN_LEAKAGE_COLS, "axis2_core")
    assert_no_target_leakage(AXIS2_ALL_FEATURES, AXIS2_FORBIDDEN_LEAKAGE_COLS, "axis2_enriched")
    assert_no_target_leakage(
        AXIS2_CAUSAL_CORE_FEATURES, AXIS2_FORBIDDEN_LEAKAGE_COLS, "axis2_causal_core"
    )
    assert_no_target_leakage(
        AXIS2_CAUSAL_ALL_FEATURES, AXIS2_FORBIDDEN_LEAKAGE_COLS, "axis2_causal_enriched"
    )

    africa_micro = repo_root / "data" / "bronze" / "africa_inclusion_micro.csv"
    corp_esg = repo_root / "data" / "bronze" / "corporate_esg_sdg12.csv"
    gated_microdata_present = africa_micro.is_file() and corp_esg.is_file()

    # Axis 1: exact survey wave rows only (no backward-carried targets)
    axis1_df = df.filter(pl.col("source_baseline_findex_account_pct").is_not_null())
    y1 = (
        axis1_df["source_baseline_findex_account_pct"].cast(pl.Float64).to_numpy() >= 50.0
    ).astype(np.int64)
    g1 = axis1_df["iso3"].to_numpy()
    x1_core = _to_feature_matrix(axis1_df, AXIS1_CORE_FEATURES)
    x1_all = _to_feature_matrix(axis1_df, AXIS1_ALL_FEATURES)

    a1_group_core = _eval_axis1_cv(x1_core, y1, g1, use_group_cv=True, compute_shap=False)
    a1_group_enr = _eval_axis1_cv(x1_all, y1, g1, use_group_cv=True, compute_shap=True)
    a1_std_core = _eval_axis1_cv(x1_core, y1, g1, use_group_cv=False, compute_shap=False)
    a1_std_enr = _eval_axis1_cv(x1_all, y1, g1, use_group_cv=False, compute_shap=False)

    # Axis 2: exact-year Ember panel with strictly causal t-1/t-2 lags (lag_year < year)
    axis2_causal_df = _build_axis2_causal_panel(df)
    y2_cold = axis2_causal_df["target_efficiency_score"].to_numpy()
    g2_cold = axis2_causal_df["iso3"].to_numpy()
    x2_cold_core = _to_feature_matrix(axis2_causal_df, AXIS2_CORE_FEATURES)
    x2_cold_all = _to_feature_matrix(axis2_causal_df, AXIS2_ALL_FEATURES)

    a2_cold_group_core = _eval_axis2_cv(
        x2_cold_core, y2_cold, g2_cold, use_group_cv=True, compute_shap=False
    )
    a2_cold_group_enr = _eval_axis2_cv(
        x2_cold_all, y2_cold, g2_cold, use_group_cv=True, compute_shap=False
    )

    axis2_lagged_df = axis2_causal_df.filter(pl.col("lag1_efficiency_score").is_not_null())
    y2_res = axis2_lagged_df["target_efficiency_score"].to_numpy()
    anc2_res = axis2_lagged_df["lag1_efficiency_score"].to_numpy()
    g2_res = axis2_lagged_df["iso3"].to_numpy()
    x2_res_core = _to_feature_matrix(axis2_lagged_df, AXIS2_CAUSAL_CORE_FEATURES)
    x2_res_all = _to_feature_matrix(axis2_lagged_df, AXIS2_CAUSAL_ALL_FEATURES)

    a2_group_core = _eval_axis2_residual_cv(
        x2_res_core, y2_res, anc2_res, g2_res, use_group_cv=True, compute_shap=False
    )
    a2_group_enr = _eval_axis2_residual_cv(
        x2_res_all, y2_res, anc2_res, g2_res, use_group_cv=True, compute_shap=True
    )
    a2_std_core = _eval_axis2_residual_cv(
        x2_res_core, y2_res, anc2_res, g2_res, use_group_cv=False, compute_shap=False
    )
    a2_std_enr = _eval_axis2_residual_cv(
        x2_res_all, y2_res, anc2_res, g2_res, use_group_cv=False, compute_shap=False
    )
    a2_temporal = _eval_axis2_temporal_holdout(axis2_causal_df, cutoff_year=2022)

    # Final full-fit pipelines for off-context runtime scoring + showcase local explanations
    trained_utc = datetime.now(UTC).isoformat()
    final_axis1_base = _build_axis1_pipeline().fit(x1_all, y1)
    final_axis1_calibrated, final_cal_method = _fit_calibrated_axis1(
        x1_all, y1, g1, use_group_cv=True
    )

    final_axis2_residual = _build_axis2_residual_pipeline().fit(x2_res_all, y2_res - anc2_res)
    final_axis2_cold_start = _build_axis2_cold_start_pipeline().fit(x2_cold_all, y2_cold)
    causal_history = _extract_country_causal_history(axis2_causal_df)

    processed_dir = repo_root / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    inc_path = processed_dir / "inclusion_model.joblib"
    eff_path = processed_dir / "efficiency_model.joblib"

    joblib.dump(
        {
            "pipeline": final_axis1_base,
            "calibrated_model": final_axis1_calibrated,
            "calibration_method": final_cal_method,
            "feature_names": list(AXIS1_ALL_FEATURES),
            "display_names": FEATURE_DISPLAY_NAMES,
            "model_version": MODEL_VERSION,
            "axis": "axis1_financial_access",
            "training_grain": "country_year_macro_open_data",
            "trained_utc": trained_utc,
            "author": AUTHOR_NAME,
        },
        inc_path,
    )
    joblib.dump(
        {
            "pipeline": final_axis2_residual,
            "feature_names": list(AXIS2_CAUSAL_ALL_FEATURES),
            "prediction_mode": "anchored_causal_residual",
            "cold_start_pipeline": final_axis2_cold_start,
            "cold_start_feature_names": list(AXIS2_ALL_FEATURES),
            "country_causal_history": causal_history,
            "display_names": FEATURE_DISPLAY_NAMES,
            "model_version": MODEL_VERSION,
            "axis": "axis2_resource_efficiency",
            "training_grain": "country_year_macro_open_data",
            "trained_utc": trained_utc,
            "author": AUTHOR_NAME,
        },
        eff_path,
    )

    # Representative African showcase local explanations on latest observed sovereign rows
    latest_df = df.sort(["iso3", "year"]).group_by("iso3", maintain_order=True).last()
    showcase_local: dict[str, Any] = {}
    showcase_subset = latest_df.filter(pl.col("iso3").is_in(list(AFRICA_SHOWCASE_ISO3)))
    if showcase_subset.height > 0:
        sx1 = _to_feature_matrix(showcase_subset, AXIS1_ALL_FEATURES)
        s1_vals, _, _ = _extract_tree_shap(final_axis1_base, sx1, is_classifier=True)
        cal_classes = list(getattr(final_axis1_calibrated, "classes_", [0, 1]))
        cal_proba_mat = np.asarray(final_axis1_calibrated.predict_proba(sx1), dtype=np.float64)
        p1_probs = (
            np.clip(cal_proba_mat[:, cal_classes.index(1)], 0.0, 1.0)
            if 1 in cal_classes
            else np.zeros(showcase_subset.height, dtype=np.float64)
        )

        # Resolve strictly causal prior-year anchor (entry.year < latest_year) matching scorer.py
        for i, row in enumerate(showcase_subset.iter_rows(named=True)):
            iso = str(row["iso3"]).strip().upper()
            obs_yr = int(row["year"])
            resolved = _resolve_causal_lags_for_year(causal_history.get(iso), obs_yr)
            if resolved is not None:
                anchor_val = float(resolved["lag1_efficiency_score"])  # type: ignore[arg-type]
                feat_map: dict[str, Any] = dict(row)
                feat_map.update(resolved)
                sx2_one = np.array(
                    [
                        [
                            float(feat_map[c]) if feat_map.get(c) is not None else float("nan")
                            for c in AXIS2_CAUSAL_ALL_FEATURES
                        ]
                    ],
                    dtype=np.float64,
                )
                s2_one, _, _ = _extract_tree_shap(
                    final_axis2_residual, sx2_one, is_classifier=False
                )
                p2_delta = float(final_axis2_residual.predict(sx2_one)[0])
                p2_score = float(np.clip(anchor_val + p2_delta, 0.0, 100.0))
                ax2_drivers = _top_local_drivers(AXIS2_CAUSAL_ALL_FEATURES, sx2_one[0], s2_one[0])
                ax2_path = "anchored_causal_residual"
                ax2_anchor: float | None = round(anchor_val, 2)
                ax2_delta: float | None = round(p2_delta, 2)
                ax2_anchor_yr: int | None = int(resolved["lag1_year"])  # type: ignore[arg-type]
            else:
                sx2_cs = np.array(
                    [
                        [
                            float(row[c]) if row.get(c) is not None else float("nan")
                            for c in AXIS2_ALL_FEATURES
                        ]
                    ],
                    dtype=np.float64,
                )
                s2_cs, _, _ = _extract_tree_shap(
                    final_axis2_cold_start, sx2_cs, is_classifier=False
                )
                p2_score = float(np.clip(final_axis2_cold_start.predict(sx2_cs)[0], 0.0, 100.0))
                ax2_drivers = _top_local_drivers(AXIS2_ALL_FEATURES, sx2_cs[0], s2_cs[0])
                ax2_path = "cold_start_macro_xgb"
                ax2_anchor = None
                ax2_delta = None
                ax2_anchor_yr = None

            showcase_local[iso] = {
                "country_name": str(row["country_name"]),
                "latest_year": obs_yr,
                "predicted_access_prob": round(float(p1_probs[i]), 4),
                "predicted_green_score": round(p2_score, 2),
                "axis2_scoring_path": ax2_path,
                "axis2_anchor_year": ax2_anchor_yr,
                "axis2_anchor_score": ax2_anchor,
                "axis2_residual_delta": ax2_delta,
                "axis1_top_drivers": _top_local_drivers(AXIS1_ALL_FEATURES, sx1[i], s1_vals[i]),
                "axis2_top_drivers": ax2_drivers,
            }

    calibration_bins = _compute_calibration_bins(y1, a1_group_enr["oof_prob"], n_bins=5)
    calibration_bins_10 = _compute_calibration_bins(y1, a1_group_enr["oof_prob"], n_bins=10)
    fairness = _compute_subgroup_fairness(axis1_df, y1, a1_group_enr["oof_prob"])

    eval_report = {
        "schema_version": "2.0",
        "author": AUTHOR_NAME,
        "model_version": MODEL_VERSION,
        "generated_utc": trained_utc,
        "training_grain": "country_year_macro_open_data",
        "gated_microdata_present": gated_microdata_present,
        "leakage_audit": {
            "status": "PASSED",
            "axis1_forbidden_cols": sorted(AXIS1_FORBIDDEN_LEAKAGE_COLS),
            "axis2_forbidden_cols": sorted(AXIS2_FORBIDDEN_LEAKAGE_COLS),
            "axis2_causal_lag_guard": "PASSED (strict lag1_year < year)",
        },
        "axis1_lightgbm": {
            "target": "source_baseline_findex_account_pct >= 50.0",
            "calibration_method": a1_group_enr["calibration_method"],
            "n_countries": int(axis1_df["iso3"].n_unique()),
            "core_features": list(AXIS1_CORE_FEATURES),
            "enriched_features": list(AXIS1_ALL_FEATURES),
            "stratified_group_kfold": {
                "core_only": _strip_arrays(a1_group_core),
                "core_plus_external": _strip_arrays(a1_group_enr),
                "delta_roc_auc": round(a1_group_enr["roc_auc"] - a1_group_core["roc_auc"], 4),
                "delta_pr_auc": round(a1_group_enr["pr_auc"] - a1_group_core["pr_auc"], 4),
                "delta_brier_score": round(
                    a1_group_enr["brier_score"] - a1_group_core["brier_score"], 4
                ),
                "delta_ece_vs_raw": round(a1_group_enr["ece_10"] - a1_group_enr["raw_ece_10"], 4),
            },
            "stratified_kfold": {
                "core_only": _strip_arrays(a1_std_core),
                "core_plus_external": _strip_arrays(a1_std_enr),
                "delta_roc_auc": round(a1_std_enr["roc_auc"] - a1_std_core["roc_auc"], 4),
                "delta_pr_auc": round(a1_std_enr["pr_auc"] - a1_std_core["pr_auc"], 4),
                "delta_brier_score": round(
                    a1_std_enr["brier_score"] - a1_std_core["brier_score"], 4
                ),
            },
            "calibration_bins": calibration_bins,
            "calibration_bins_10": calibration_bins_10,
            "fairness_subgroups": fairness,
        },
        "axis2_xgboost": {
            "target": "clip(100 - ext_ember_gco2_per_kwh / 10, 0, 100)",
            "prediction_mode": "anchored_causal_residual",
            "n_countries": int(axis2_lagged_df["iso3"].n_unique()),
            "core_features": list(AXIS2_CAUSAL_CORE_FEATURES),
            "enriched_features": list(AXIS2_CAUSAL_ALL_FEATURES),
            "cold_start_features": list(AXIS2_ALL_FEATURES),
            "group_kfold": {
                "core_only": _strip_arrays(a2_group_core),
                "core_plus_external": _strip_arrays(a2_group_enr),
                "delta_rmse": round(a2_group_enr["rmse"] - a2_group_core["rmse"], 4),
                "delta_mae": round(a2_group_enr["mae"] - a2_group_core["mae"], 4),
                "delta_r2": round(a2_group_enr["r2"] - a2_group_core["r2"], 4),
            },
            "standard_kfold": {
                "core_only": _strip_arrays(a2_std_core),
                "core_plus_external": _strip_arrays(a2_std_enr),
                "delta_rmse": round(a2_std_enr["rmse"] - a2_std_core["rmse"], 4),
                "delta_mae": round(a2_std_enr["mae"] - a2_std_core["mae"], 4),
                "delta_r2": round(a2_std_enr["r2"] - a2_std_core["r2"], 4),
            },
            "cold_start_group_kfold": {
                "core_only": _strip_arrays(a2_cold_group_core),
                "core_plus_external": _strip_arrays(a2_cold_group_enr),
                "delta_rmse": round(a2_cold_group_enr["rmse"] - a2_cold_group_core["rmse"], 4),
                "delta_mae": round(a2_cold_group_enr["mae"] - a2_cold_group_core["mae"], 4),
                "delta_r2": round(a2_cold_group_enr["r2"] - a2_cold_group_core["r2"], 4),
            },
            "temporal_holdout_2023_2025": a2_temporal,
        },
    }

    shap_summary = {
        "schema_version": "2.0",
        "author": AUTHOR_NAME,
        "model_version": MODEL_VERSION,
        "generated_utc": trained_utc,
        "additivity_tolerance": SHAP_ADDITIVITY_TOL,
        "axis1_max_additivity_error": float(a1_group_enr["max_shap_additivity_error"]),
        "axis2_max_additivity_error": float(a2_group_enr["max_shap_additivity_error"]),
        "axis1_global_importance": _global_shap_ranking(
            AXIS1_ALL_FEATURES, a1_group_enr["oof_shap"]
        ),
        "axis2_global_importance": _global_shap_ranking(
            AXIS2_CAUSAL_ALL_FEATURES, a2_group_enr["oof_shap"]
        ),
        "africa_showcase_explanations": showcase_local,
    }

    eval_report_path = processed_dir / "ml_evaluation_report.json"
    shap_summary_path = processed_dir / "shap_summary.json"
    eval_report_path.write_text(json.dumps(eval_report, indent=2) + "\n", encoding="utf-8")
    shap_summary_path.write_text(json.dumps(shap_summary, indent=2) + "\n", encoding="utf-8")

    _update_data_manifest(repo_root, (eval_report_path, shap_summary_path, inc_path, eff_path))
    return eval_report
