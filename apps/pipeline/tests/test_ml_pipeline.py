"""Tests for dual-axis LightGBM/XGBoost trainer, anti-leakage guards, SHAP additivity, and scorer."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from verigreen_ai.ml import ApplicantMLFeatures, score_applicant_off_context
from verigreen_pipeline.ml.features import (
    AXIS1_ALL_FEATURES,
    AXIS1_FORBIDDEN_LEAKAGE_COLS,
    AXIS2_ALL_FEATURES,
    AXIS2_CAUSAL_ALL_FEATURES,
    AXIS2_FORBIDDEN_LEAKAGE_COLS,
    assert_no_target_leakage,
)
from verigreen_pipeline.ml.trainer import (
    _build_axis2_causal_panel,
    _eval_axis1_cv,
    _eval_axis2_cv,
    _eval_axis2_residual_cv,
    _extract_tree_shap,
    _fit_calibrated_axis1,
    _verify_group_isolation,
    train_dual_axis_models,
)


def _synthetic_macro_panel(*, null_branches_col: bool = False) -> pl.DataFrame:
    """Create a multi-country panel with realistic variation and optional all-null feature col."""
    rng = np.random.default_rng(42)
    countries = [f"C{idx:02d}" for idx in range(20)]
    rows = []
    for c_idx, iso in enumerate(countries):
        is_africa = c_idx % 2 == 0
        base_gdp = 1500.0 + c_idx * 900.0
        for year in (2014, 2017, 2021, 2024):
            clean_share = min(95.0, max(5.0, 20.0 + c_idx * 3.5 + rng.normal(0.0, 4.0)))
            gco2 = max(30.0, 750.0 - clean_share * 6.5 + rng.normal(0.0, 25.0))
            elec_access = min(100.0, max(18.0, 35.0 + c_idx * 3.2))
            findex_exact = float(min(98.0, max(12.0, 22.0 + c_idx * 3.4 + rng.normal(0.0, 4.0))))
            branches = (
                None if (null_branches_col or (c_idx == 1 and year == 2024)) else 3.0 + c_idx * 1.1
            )
            rows.append(
                {
                    "iso3": iso,
                    "country_name": f"Country {iso}",
                    "year": year,
                    "is_africa": is_africa,
                    "findex_account_pct": findex_exact,
                    "findex_female_account_pct": findex_exact - 4.0,
                    "imf_fas_branches_per_100k": branches,
                    "imf_fas_atms_per_100k": 5.0 + c_idx * 2.5,
                    "wb_private_credit_pct_gdp": 12.0 + c_idx * 3.0,
                    "wb_gdp_per_capita_usd": base_gdp,
                    "population": float(5_000_000 + c_idx * 1_000_000),
                    "source_baseline_findex_account_pct": findex_exact
                    if year in (2014, 2017, 2021, 2024)
                    else None,
                    "wb_electricity_access_pct": elec_access,
                    "wb_clean_cooking_pct": max(5.0, elec_access - 12.0),
                    "wb_renewable_energy_pct": clean_share,
                    "ext_unep_dmc_per_gdp": 0.8 + (20 - c_idx) * 0.08,
                    "ext_unep_dmc_per_capita": 4.0 + c_idx * 0.4,
                    "ember_ci_source_year": year,
                    "ext_ember_gco2_per_kwh": float(gco2),
                    "ext_ember_renewables_share_pct": clean_share,
                    "axis1_financial_access_score": findex_exact,
                    "axis2_resource_efficiency_score": float(
                        max(0.0, min(100.0, 100.0 - gco2 / 10.0))
                    ),
                }
            )
    return pl.DataFrame(
        rows,
        schema_overrides={"imf_fas_branches_per_100k": pl.Float64},
    )


def test_leakage_guard_rejects_all_forbidden_columns() -> None:
    """Every forbidden target-derived column must raise ValueError if included as a feature."""
    for col in AXIS1_FORBIDDEN_LEAKAGE_COLS:
        with pytest.raises(ValueError, match="Target leakage detected"):
            assert_no_target_leakage(
                [*AXIS1_ALL_FEATURES, col], AXIS1_FORBIDDEN_LEAKAGE_COLS, "ax1"
            )

    for col in AXIS2_FORBIDDEN_LEAKAGE_COLS:
        with pytest.raises(ValueError, match="Target leakage detected"):
            assert_no_target_leakage(
                [*AXIS2_ALL_FEATURES, col], AXIS2_FORBIDDEN_LEAKAGE_COLS, "ax2"
            )
        with pytest.raises(ValueError, match="Target leakage detected"):
            assert_no_target_leakage(
                [*AXIS2_CAUSAL_ALL_FEATURES, col], AXIS2_FORBIDDEN_LEAKAGE_COLS, "ax2_causal"
            )


def test_train_dual_axis_ablation_shap_and_scorer(tmp_path: Path) -> None:
    """End-to-end trainer verifies CV ablation, SHAP additivity, warm SLA, and scorer paths."""
    (tmp_path / "data" / "gold").mkdir(parents=True, exist_ok=True)
    panel = _synthetic_macro_panel()
    extra = panel.filter(pl.col("iso3").is_in(["C00", "C02"])).with_columns(
        pl.when(pl.col("iso3") == "C00").then(pl.lit("KEN")).otherwise(pl.lit("NGA")).alias("iso3")
    )
    full_panel = pl.concat([panel, extra])

    report = train_dual_axis_models(root=tmp_path, panel_df=full_panel)
    assert report["leakage_audit"]["status"] == "PASSED"
    assert report["training_grain"] == "country_year_macro_open_data"
    assert report["gated_microdata_present"] is False

    a1_grp = report["axis1_lightgbm"]["stratified_group_kfold"]
    assert a1_grp["core_plus_external"]["n_rows"] == full_panel.height
    assert 0.0 <= a1_grp["core_plus_external"]["roc_auc"] <= 1.0
    assert 0.0 <= a1_grp["core_plus_external"]["brier_score"] <= 1.0
    assert 0.0 <= a1_grp["core_plus_external"]["ece_10"] <= 1.0
    assert len(report["axis1_lightgbm"]["calibration_bins"]) == 5
    assert len(report["axis1_lightgbm"]["calibration_bins_10"]) == 10

    fairness = report["axis1_lightgbm"]["fairness_subgroups"]
    assert fairness["subgroups"]["africa"]["n"] > 0
    assert fairness["subgroups"]["non_africa"]["n"] > 0

    a2_grp = report["axis2_xgboost"]["group_kfold"]
    assert report["axis2_xgboost"]["prediction_mode"] == "anchored_causal_residual"
    assert a2_grp["core_plus_external"]["rmse"] >= 0.0
    assert "persistence_mae" in a2_grp["core_plus_external"]
    assert "cold_start_group_kfold" in report["axis2_xgboost"]

    shap_json = json.loads(
        (tmp_path / "data" / "processed" / "shap_summary.json").read_text(encoding="utf-8")
    )
    assert shap_json["axis1_max_additivity_error"] < 1e-4
    assert shap_json["axis2_max_additivity_error"] < 1e-4
    assert len(shap_json["axis1_global_importance"]) == len(AXIS1_ALL_FEATURES)
    assert len(shap_json["axis2_global_importance"]) == len(AXIS2_CAUSAL_ALL_FEATURES)
    assert "KEN" in shap_json["africa_showcase_explanations"]
    assert (tmp_path / "data" / "DATA_MANIFEST.json").is_file()

    # Live joblib scorer check + warm latency SLA (trace-aware under --cov line tracing)
    sample = ApplicantMLFeatures(
        country_iso3="ken",
        claimed_solar_share_pct=75.0,
        monthly_verified_revenue_usd=2000.0,
        energy_spend_usd=140.0,
    ).__dict__
    score_applicant_off_context(sample, root=tmp_path)  # warm up cached TreeExplainer
    live_res = score_applicant_off_context(sample, root=tmp_path)
    assert live_res["scoring_mode"] == "joblib_live"
    assert live_res["driver_method"] == "tree_shap"
    assert live_res["country_iso3"] == "KEN"
    assert live_res["axis2_scoring_path"] == "anchored_causal_residual"
    assert live_res["axis2_anchor_year"] == 2021  # strictly < 2024 (zero same/future-year leakage)
    assert live_res["axis2_anchor_score"] is not None
    assert live_res["axis2_residual_delta"] is not None
    sla_ms = 1500.0 if sys.gettrace() is not None else 250.0
    assert live_res["latency_ms"] < sla_ms
    assert live_res["execution_id"].startswith("ml_exec_")
    assert 0.0 <= live_res["access_prob"] <= 1.0
    assert 0.0 <= live_res["green_score"] <= 100.0
    assert len(live_res["top_5_shap_drivers"]) == 5
    # Balanced top-5 preserves BOTH Axis 2 and Axis 1 drivers with explicit shap_unit
    axes_present = {d["axis"] for d in live_res["top_5_shap_drivers"]}
    assert axes_present == {"resource_efficiency", "financial_access"}
    assert all("shap_unit" in d for d in live_res["top_5_shap_drivers"])
    assert len(live_res["axis1_top_drivers"]) > 0
    assert len(live_res["axis2_top_drivers"]) > 0

    # Historical year with no prior Ember year (2014) routes to cold_start_macro_xgb (zero future leak)
    earliest_res = score_applicant_off_context({"country_iso3": "KEN", "year": 2014}, root=tmp_path)
    assert earliest_res["axis2_scoring_path"] == "cold_start_macro_xgb"
    assert earliest_res["axis2_anchor_year"] is None

    # Stale 16-year Ember observation in quadrant fallback routes to cold_start_macro_xgb
    (tmp_path / "data" / "processed" / "country_latest_quadrant.json").write_text(
        json.dumps(
            [
                {
                    "iso3": "ESH",
                    "latest_year": 2025,
                    "is_africa": True,
                    "ember_ci_source_year": 2009,
                    "ext_ember_gco2_per_kwh": 650.0,
                    "axis2_resource_efficiency_score": 35.0,
                }
            ]
        ),
        encoding="utf-8",
    )
    stale_res = score_applicant_off_context({"country_iso3": "ESH", "year": 2025}, root=tmp_path)
    assert stale_res["axis2_scoring_path"] == "cold_start_macro_xgb"
    assert stale_res["axis2_anchor_year"] is None

    # Unseen territory cold-start path under live joblib models uses cold_start_macro_xgb
    cold_res = score_applicant_off_context(
        {"country_iso3": "ZZZ", "monthly_verified_revenue_usd": 2000.0, "energy_spend_usd": 140.0},
        root=tmp_path,
    )
    assert cold_res["scoring_mode"] == "joblib_live"
    assert cold_res["axis2_scoring_path"] == "cold_start_macro_xgb"
    assert 0.0 <= cold_res["macro_green_score"] <= 100.0
    assert len(cold_res["top_5_shap_drivers"]) == 5
    assert {d["axis"] for d in cold_res["top_5_shap_drivers"]} == {
        "resource_efficiency",
        "financial_access",
    }

    # None/NaN resilience on live scorer (must not crash or emit NaN)
    dirty_res = score_applicant_off_context(
        {
            "country_iso3": None,
            "claimed_solar_share_pct": None,
            "monthly_verified_revenue_usd": float("nan"),
            "energy_spend_usd": float("inf"),
        },
        root=tmp_path,
    )
    assert dirty_res["country_iso3"] == "NGA"
    assert math.isfinite(dirty_res["access_prob"])
    assert math.isfinite(dirty_res["green_score"])

    # Fallback scorer: valid 0.0 prior scores preserved + unseen ISO-3 handled gracefully
    fallback_root = tmp_path / "fallback_env"
    (fallback_root / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (fallback_root / "data" / "processed" / "country_latest_quadrant.json").write_text(
        json.dumps(
            [
                {
                    "iso3": "ZERO",
                    "is_africa": False,
                    "axis1_financial_access_score": 0.0,
                    "axis2_resource_efficiency_score": 0.0,
                    "wb_private_credit_pct_gdp": 10.0,
                },
                {
                    "iso3": "CLEAN",
                    "is_africa": True,
                    "ext_ember_gco2_per_kwh": 0.0,
                    "axis1_financial_access_score": 45.0,
                    "axis2_resource_efficiency_score": 92.0,
                },
            ]
        ),
        encoding="utf-8",
    )
    zero_res = score_applicant_off_context({"country_iso3": "ZERO"}, root=fallback_root)
    assert zero_res["scoring_mode"] == "country_prior_fallback"
    assert zero_res["driver_method"] == "prior_heuristic"
    assert zero_res["macro_access_prob"] == 0.0
    assert zero_res["macro_green_score"] == 0.0

    clean_res = score_applicant_off_context({"country_iso3": "CLEAN"}, root=fallback_root)
    assert clean_res["macro_green_score"] == 100.0

    unseen_res = score_applicant_off_context({"country_iso3": "ZZZ"}, root=fallback_root)
    assert unseen_res["country_iso3"] == "ZZZ"
    assert math.isfinite(unseen_res["green_score"])


def test_trainer_edge_cases_and_failure_guards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """All-NaN columns succeed with keep_empty_features; invalid splits/additivity fail loudly."""
    all_null_panel = _synthetic_macro_panel(null_branches_col=True)
    report = train_dual_axis_models(root=tmp_path, panel_df=all_null_panel)
    assert report["leakage_audit"]["status"] == "PASSED"

    with pytest.raises(ValueError, match="missing required columns"):
        train_dual_axis_models(root=tmp_path, panel_df=pl.DataFrame({"iso3": ["KEN"]}))

    with pytest.raises(ValueError, match="at least 2 unique country groups"):
        _eval_axis1_cv(
            np.ones((4, 2)),
            np.array([0, 0, 1, 1]),
            np.array(["A", "A", "A", "A"]),
            use_group_cv=True,
        )

    with pytest.raises(ValueError, match="at least 2 samples in each class"):
        _eval_axis1_cv(
            np.ones((4, 2)),
            np.array([0, 1, 1, 1]),
            np.array(["A", "B", "C", "D"]),
            use_group_cv=True,
        )

    with pytest.raises(ValueError, match="at least 2 unique country groups"):
        _eval_axis2_cv(
            np.ones((4, 2)),
            np.array([10.0, 20.0, 30.0, 40.0]),
            np.array(["A", "A", "A", "A"]),
            use_group_cv=True,
        )

    with pytest.raises(ValueError, match="at least 2 unique country groups"):
        _eval_axis2_residual_cv(
            np.ones((4, 2)),
            np.array([10.0, 20.0, 30.0, 40.0]),
            np.array([10.0, 19.0, 29.0, 39.0]),
            np.array(["A", "A", "A", "A"]),
            use_group_cv=True,
        )

    dup_year_df = pl.DataFrame(
        {
            "iso3": ["KEN", "KEN"],
            "year": [2024, 2024],
            "ember_ci_source_year": [2024, 2024],
            "ext_ember_gco2_per_kwh": [100.0, 100.0],
            "ext_ember_renewables_share_pct": [90.0, 90.0],
        }
    )
    with pytest.raises(AssertionError, match="Causal lag ordering violation"):
        _build_axis2_causal_panel(dup_year_df)

    # Single-class inner validation fold triggers safe raw fallback instead of isotonic collapse
    _, cal_fb_method = _fit_calibrated_axis1(
        np.arange(12, dtype=np.float64).reshape(6, 2),
        np.array([0, 0, 1, 1, 1, 1], dtype=np.int64),
        np.array(["G0", "G0", "G1", "G1", "G2", "G2"]),
        use_group_cv=True,
    )
    assert cal_fb_method == "raw_fallback_small_fold"

    with pytest.raises(AssertionError, match="Group leakage"):
        _verify_group_isolation(
            np.array(["A", "B", "A"]),
            [(np.array([0, 1]), np.array([2]))],
        )

    import joblib as _jl

    monkeypatch.setattr("verigreen_pipeline.ml.trainer.SHAP_ADDITIVITY_TOL", -1.0)
    bundle = _jl.load(tmp_path / "data" / "processed" / "efficiency_model.joblib")
    with pytest.raises(AssertionError, match="SHAP additivity check failed"):
        _extract_tree_shap(
            bundle["pipeline"],
            np.zeros((2, len(bundle["feature_names"])), dtype=np.float64),
            is_classifier=False,
        )
