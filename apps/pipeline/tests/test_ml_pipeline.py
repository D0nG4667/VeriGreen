"""Tests for dual-axis LightGBM/XGBoost trainer, anti-leakage guards, SHAP additivity, and scorer."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from verigreen_ai.ml import ApplicantMLFeatures, score_applicant_off_context
from verigreen_pipeline.ml.features import (
    AXIS1_ALL_FEATURES,
    AXIS1_FORBIDDEN_LEAKAGE_COLS,
    AXIS2_ALL_FEATURES,
    AXIS2_FORBIDDEN_LEAKAGE_COLS,
    assert_no_target_leakage,
)
from verigreen_pipeline.ml.trainer import train_dual_axis_models


def _synthetic_macro_panel() -> pl.DataFrame:
    """Create a multi-country panel with realistic variation and partial missingness."""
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
            rows.append(
                {
                    "iso3": iso,
                    "country_name": f"Country {iso}",
                    "year": year,
                    "is_africa": is_africa,
                    "findex_account_pct": findex_exact,
                    "findex_female_account_pct": findex_exact - 4.0,
                    "imf_fas_branches_per_100k": None
                    if (c_idx == 1 and year == 2024)
                    else 3.0 + c_idx * 1.1,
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
    return pl.DataFrame(rows)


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


def test_train_dual_axis_ablation_shap_and_scorer(tmp_path: Path) -> None:
    """End-to-end trainer verifies CV ablation, SHAP additivity, and both scorer paths."""
    (tmp_path / "data" / "gold").mkdir(parents=True, exist_ok=True)
    panel = _synthetic_macro_panel()
    # Include NGA & KEN rows to verify Africa showcase explanations path
    extra = panel.filter(pl.col("iso3").is_in(["C00", "C02"])).with_columns(
        pl.when(pl.col("iso3") == "C00").then(pl.lit("KEN")).otherwise(pl.lit("NGA")).alias("iso3")
    )
    full_panel = pl.concat([panel, extra])

    report = train_dual_axis_models(root=tmp_path, panel_df=full_panel)
    assert report["leakage_audit"]["status"] == "PASSED"
    assert report["training_grain"] == "country_year_macro_open_data"
    assert report["gated_microdata_present"] is False

    a1_grp = report["axis1_lightgbm"]["stratified_group_kfold"]
    assert a1_grp["core_only"]["n_rows"] == full_panel.height
    assert 0.0 <= a1_grp["core_plus_external"]["roc_auc"] <= 1.0
    assert 0.0 <= a1_grp["core_plus_external"]["brier_score"] <= 1.0
    assert "delta_roc_auc" in a1_grp
    assert len(report["axis1_lightgbm"]["calibration_bins"]) == 5

    fairness = report["axis1_lightgbm"]["fairness_subgroups"]
    assert fairness["subgroups"]["africa"]["n"] > 0
    assert fairness["subgroups"]["non_africa"]["n"] > 0

    a2_grp = report["axis2_xgboost"]["group_kfold"]
    assert a2_grp["core_plus_external"]["rmse"] >= 0.0
    assert "delta_rmse" in a2_grp

    shap_path = tmp_path / "data" / "processed" / "shap_summary.json"
    assert shap_path.is_file()
    shap_json = json.loads(shap_path.read_text(encoding="utf-8"))
    assert shap_json["axis1_max_additivity_error"] < 1e-4
    assert shap_json["axis2_max_additivity_error"] < 1e-4
    assert len(shap_json["axis1_global_importance"]) == len(AXIS1_ALL_FEATURES)
    assert "KEN" in shap_json["africa_showcase_explanations"]
    assert (tmp_path / "data" / "DATA_MANIFEST.json").is_file()

    # Live joblib scorer check
    sample = ApplicantMLFeatures(
        country_iso3="KEN",
        claimed_solar_share_pct=75.0,
        monthly_verified_revenue_usd=2000.0,
        energy_spend_usd=140.0,
    ).__dict__
    live_res = score_applicant_off_context(sample, root=tmp_path)
    assert live_res["scoring_mode"] == "joblib_live"
    assert live_res["execution_id"].startswith("ml_exec_")
    assert 0.0 <= live_res["access_prob"] <= 1.0
    assert 0.0 <= live_res["green_score"] <= 100.0
    assert len(live_res["top_5_shap_drivers"]) == 5

    # Fallback scorer check when .joblib artifacts are absent
    fallback_root = tmp_path / "fallback_env"
    (fallback_root / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (fallback_root / "data" / "processed" / "country_latest_quadrant.json").write_text(
        json.dumps(
            [
                {
                    "iso3": "KEN",
                    "is_africa": True,
                    "axis1_financial_access_score": 45.0,
                    "axis2_resource_efficiency_score": 87.96,
                    "wb_private_credit_pct_gdp": 31.4,
                }
            ]
        ),
        encoding="utf-8",
    )
    fb_res = score_applicant_off_context(sample, root=fallback_root)
    assert fb_res["scoring_mode"] == "country_prior_fallback"
    assert len(fb_res["top_5_shap_drivers"]) >= 3
