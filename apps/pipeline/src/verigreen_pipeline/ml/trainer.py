"""Dual-axis classical ML trainer, core-vs-enriched ablation, and out-of-fold SHAP verification."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import polars as pl
import shap
from lightgbm import LGBMClassifier
from numpy.typing import NDArray
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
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
    AXIS2_CORE_FEATURES,
    AXIS2_FORBIDDEN_LEAKAGE_COLS,
    FEATURE_DISPLAY_NAMES,
    assert_no_target_leakage,
)

AUTHOR_NAME = TEAM_AUTHORS
MODEL_VERSION = "verigreen-ml-v1.0"
SHAP_ADDITIVITY_TOL = 1e-4
AFRICA_SHOWCASE_ISO3: tuple[str, ...] = ("KEN", "NGA", "UGA", "ETH", "ZAF", "GHA")


def _build_axis1_pipeline() -> Pipeline:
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


def _build_axis2_pipeline() -> Pipeline:
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            (
                "model",
                XGBRegressor(
                    n_estimators=120,
                    learning_rate=0.05,
                    max_depth=4,
                    subsample=0.8,
                    colsample_bytree=0.8,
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
    oof_shap = np.zeros_like(x_mat) if compute_shap else None
    max_shap_err = 0.0

    for tr_idx, va_idx in splits:
        pipe = _build_axis1_pipeline()
        pipe.fit(x_mat[tr_idx], y_vec[tr_idx])
        model = pipe.named_steps["model"]
        classes = list(getattr(model, "classes_", [0, 1]))
        proba_mat = np.asarray(pipe.predict_proba(x_mat[va_idx]), dtype=np.float64)
        if 1 in classes:
            probs = proba_mat[:, classes.index(1)]
        else:
            probs = np.zeros(len(va_idx), dtype=np.float64)
        oof_prob[va_idx] = probs
        if compute_shap and oof_shap is not None:
            fold_shap, _, fold_err = _extract_tree_shap(pipe, x_mat[va_idx], is_classifier=True)
            oof_shap[va_idx] = fold_shap
            max_shap_err = max(max_shap_err, fold_err)

    oof_pred = (oof_prob >= 0.5).astype(int)
    return {
        "n_rows": int(len(y_vec)),
        "n_splits": int(n_splits),
        "positive_rate": round(float(np.mean(y_vec)), 4),
        "roc_auc": round(float(roc_auc_score(y_vec, oof_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_vec, oof_prob)), 4),
        "f1": round(float(f1_score(y_vec, oof_pred)), 4),
        "accuracy": round(float(accuracy_score(y_vec, oof_pred)), 4),
        "brier_score": round(float(brier_score_loss(y_vec, oof_prob)), 4),
        "oof_prob": oof_prob,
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
    oof_shap = np.zeros_like(x_mat) if compute_shap else None
    max_shap_err = 0.0

    for tr_idx, va_idx in splits:
        pipe = _build_axis2_pipeline()
        pipe.fit(x_mat[tr_idx], y_vec[tr_idx])
        preds = np.asarray(pipe.predict(x_mat[va_idx]), dtype=np.float64)
        oof_pred[va_idx] = preds
        if compute_shap and oof_shap is not None:
            fold_shap, _, fold_err = _extract_tree_shap(pipe, x_mat[va_idx], is_classifier=False)
            oof_shap[va_idx] = fold_shap
            max_shap_err = max(max_shap_err, fold_err)

    return {
        "n_rows": int(len(y_vec)),
        "n_splits": int(n_splits),
        "rmse": round(float(root_mean_squared_error(y_vec, oof_pred)), 4),
        "mae": round(float(mean_absolute_error(y_vec, oof_pred)), 4),
        "r2": round(float(r2_score(y_vec, oof_pred)), 4),
        "oof_pred": oof_pred,
        "oof_shap": oof_shap,
        "max_shap_additivity_error": max_shap_err,
    }


def _strip_arrays(metrics: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in metrics.items() if k not in {"oof_prob", "oof_pred", "oof_shap"}}


def _compute_calibration_bins(
    y_true: NDArray[np.int64],
    y_prob: NDArray[np.float64],
    *,
    n_bins: int = 5,
) -> list[dict[str, Any]]:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: list[dict[str, Any]] = []
    for idx in range(n_bins):
        low = float(edges[idx])
        high = float(edges[idx + 1])
        mask = (y_prob >= low) & (y_prob <= high if idx == n_bins - 1 else y_prob < high)
        count = int(np.sum(mask))
        bins.append(
            {
                "bin_lower": round(low, 2),
                "bin_upper": round(high, 2),
                "count": count,
                "mean_predicted_prob": round(float(np.mean(y_prob[mask])), 4) if count else None,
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
            }
            continue
        ys = y_true[mask]
        ps = y_prob[mask]
        single_class = len(np.unique(ys)) < 2
        subgroups[name] = {
            "n": n,
            "positive_rate": round(float(np.mean(ys)), 4),
            "predicted_positive_rate": round(float(np.mean(ps >= 0.5)), 4),
            "roc_auc": None if single_class else round(float(roc_auc_score(ys, ps)), 4),
            "pr_auc": None if single_class else round(float(average_precision_score(ys, ps)), 4),
            "brier_score": round(float(brier_score_loss(ys, ps)), 4),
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
    """Train dual-axis LightGBM/XGBoost pipelines with anti-leakage CV and out-of-fold SHAP."""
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

    # Axis 2: exact-year Ember observations only
    axis2_df = df.filter(
        pl.col("ext_ember_gco2_per_kwh").is_not_null()
        & (pl.col("ember_ci_source_year") == pl.col("year"))
    )
    y2 = np.clip(
        100.0 - axis2_df["ext_ember_gco2_per_kwh"].cast(pl.Float64).to_numpy() / 10.0,
        0.0,
        100.0,
    ).astype(np.float64)
    g2 = axis2_df["iso3"].to_numpy()
    x2_core = _to_feature_matrix(axis2_df, AXIS2_CORE_FEATURES)
    x2_all = _to_feature_matrix(axis2_df, AXIS2_ALL_FEATURES)

    a2_group_core = _eval_axis2_cv(x2_core, y2, g2, use_group_cv=True, compute_shap=False)
    a2_group_enr = _eval_axis2_cv(x2_all, y2, g2, use_group_cv=True, compute_shap=True)
    a2_std_core = _eval_axis2_cv(x2_core, y2, g2, use_group_cv=False, compute_shap=False)
    a2_std_enr = _eval_axis2_cv(x2_all, y2, g2, use_group_cv=False, compute_shap=False)

    # Final full-fit pipelines for off-context runtime scoring + showcase local explanations
    trained_utc = datetime.now(UTC).isoformat()
    final_axis1 = _build_axis1_pipeline().fit(x1_all, y1)
    final_axis2 = _build_axis2_pipeline().fit(x2_all, y2)

    processed_dir = repo_root / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    inc_path = processed_dir / "inclusion_model.joblib"
    eff_path = processed_dir / "efficiency_model.joblib"

    joblib.dump(
        {
            "pipeline": final_axis1,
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
            "pipeline": final_axis2,
            "feature_names": list(AXIS2_ALL_FEATURES),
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
        sx2 = _to_feature_matrix(showcase_subset, AXIS2_ALL_FEATURES)
        s1_vals, _, _ = _extract_tree_shap(final_axis1, sx1, is_classifier=True)
        s2_vals, _, _ = _extract_tree_shap(final_axis2, sx2, is_classifier=False)
        p1_probs = np.asarray(final_axis1.predict_proba(sx1)[:, 1], dtype=np.float64)
        p2_scores = np.clip(np.asarray(final_axis2.predict(sx2), dtype=np.float64), 0.0, 100.0)
        for i, row in enumerate(showcase_subset.iter_rows(named=True)):
            iso = str(row["iso3"])
            showcase_local[iso] = {
                "country_name": str(row["country_name"]),
                "latest_year": int(row["year"]),
                "predicted_access_prob": round(float(p1_probs[i]), 4),
                "predicted_green_score": round(float(p2_scores[i]), 2),
                "axis1_top_drivers": _top_local_drivers(AXIS1_ALL_FEATURES, sx1[i], s1_vals[i]),
                "axis2_top_drivers": _top_local_drivers(AXIS2_ALL_FEATURES, sx2[i], s2_vals[i]),
            }

    calibration_bins = _compute_calibration_bins(y1, a1_group_enr["oof_prob"])
    fairness = _compute_subgroup_fairness(axis1_df, y1, a1_group_enr["oof_prob"])

    eval_report = {
        "schema_version": "1.0",
        "author": AUTHOR_NAME,
        "model_version": MODEL_VERSION,
        "generated_utc": trained_utc,
        "training_grain": "country_year_macro_open_data",
        "gated_microdata_present": gated_microdata_present,
        "leakage_audit": {
            "status": "PASSED",
            "axis1_forbidden_cols": sorted(AXIS1_FORBIDDEN_LEAKAGE_COLS),
            "axis2_forbidden_cols": sorted(AXIS2_FORBIDDEN_LEAKAGE_COLS),
        },
        "axis1_lightgbm": {
            "target": "source_baseline_findex_account_pct >= 50.0",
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
            "fairness_subgroups": fairness,
        },
        "axis2_xgboost": {
            "target": "clip(100 - ext_ember_gco2_per_kwh / 10, 0, 100)",
            "n_countries": int(axis2_df["iso3"].n_unique()),
            "core_features": list(AXIS2_CORE_FEATURES),
            "enriched_features": list(AXIS2_ALL_FEATURES),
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
        },
    }

    shap_summary = {
        "schema_version": "1.0",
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
            AXIS2_ALL_FEATURES, a2_group_enr["oof_shap"]
        ),
        "africa_showcase_explanations": showcase_local,
    }

    eval_report_path = processed_dir / "ml_evaluation_report.json"
    shap_summary_path = processed_dir / "shap_summary.json"
    eval_report_path.write_text(json.dumps(eval_report, indent=2) + "\n", encoding="utf-8")
    shap_summary_path.write_text(json.dumps(shap_summary, indent=2) + "\n", encoding="utf-8")

    _update_data_manifest(repo_root, (eval_report_path, shap_summary_path))
    return eval_report
