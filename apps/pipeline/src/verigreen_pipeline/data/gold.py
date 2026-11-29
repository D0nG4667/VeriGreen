"""Gold Layer: Dual-axis scoring, MECE quarantine, Ranking-Flip check, and executive_metrics.json SSOT."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from verigreen_domain.schemas import MECE_BUCKETS, QUADRANT_BY_ID
from verigreen_pipeline.data.ingestion import inspect_gated_dropins, sha256_file
from verigreen_pipeline.data.silver import build_silver_tables


def _winsorized_minmax_0_100(series: pl.Series, higher_is_better: bool = True) -> pl.Series:
    """Scale a numeric Polars Series to [0, 100] with 2nd/98th-percentile winsorization."""
    non_null = series.drop_nulls()
    if non_null.len() == 0:
        return pl.Series(series.name, [50.0] * series.len(), dtype=pl.Float64)

    q_low = float(non_null.quantile(0.02) or 0.0)
    q_high = float(non_null.quantile(0.98) or 0.0)
    clipped = series.clip(q_low, q_high) if q_high > q_low else series
    span = q_high - q_low
    if span <= 1e-9:
        scaled = pl.Series(
            series.name, [50.0 if v is not None else None for v in clipped], dtype=pl.Float64
        )
    else:
        raw_scaled = [
            (((float(v) - q_low) / span) * 100.0) if v is not None else None for v in clipped
        ]
        if not higher_is_better:
            raw_scaled = [(100.0 - x) if x is not None else None for x in raw_scaled]
        scaled = pl.Series(series.name, raw_scaled, dtype=pl.Float64)
    return scaled


def _compute_dual_axis_scores(df: pl.DataFrame) -> pl.DataFrame:
    """Compute Axis 1 (Financial Access 0-100) and Axis 2 (Resource Efficiency 0-100)."""
    findex_s = _winsorized_minmax_0_100(df["findex_account_pct"], higher_is_better=True)
    credit_s = _winsorized_minmax_0_100(df["wb_private_credit_pct_gdp"], higher_is_better=True)
    elec_s = _winsorized_minmax_0_100(df["wb_electricity_access_pct"], higher_is_better=True)
    branch_s = _winsorized_minmax_0_100(df["imf_fas_branches_per_100k"], higher_is_better=True)

    ci_s = _winsorized_minmax_0_100(df["ext_ember_gco2_per_kwh"], higher_is_better=False)
    dmc_gdp_s = _winsorized_minmax_0_100(df["ext_unep_dmc_per_gdp"], higher_is_better=False)
    renew_s = _winsorized_minmax_0_100(df["ext_ember_renewables_share_pct"], higher_is_better=True)

    scored = df.with_columns(
        findex_s.alias("_s_findex"),
        credit_s.alias("_s_credit"),
        elec_s.alias("_s_elec"),
        branch_s.alias("_s_branch"),
        ci_s.alias("_s_ci"),
        dmc_gdp_s.alias("_s_dmc_gdp"),
        renew_s.alias("_s_renew"),
    )

    scored = scored.with_columns(
        pl.mean_horizontal(["_s_findex", "_s_credit", "_s_elec", "_s_branch"])
        .round(2)
        .alias("axis1_financial_access_score"),
        pl.mean_horizontal(["_s_ci", "_s_dmc_gdp", "_s_renew"])
        .round(2)
        .alias("axis2_resource_efficiency_score"),
        (
            pl.col("findex_account_pct").is_not_null()
            & pl.col("ext_ember_gco2_per_kwh").is_not_null()
            & pl.col("ext_unep_dmc_per_gdp").is_not_null()
        ).alias("has_complete_dual_axis_evidence"),
    ).drop("_s_findex", "_s_credit", "_s_elec", "_s_branch", "_s_ci", "_s_dmc_gdp", "_s_renew")
    return scored


def _assign_quadrant_and_mece(latest_df: pl.DataFrame) -> tuple[pl.DataFrame, float, float]:
    """Assign typed quadrant_id and MECE bucket_id around verified median cutoffs."""
    verified = latest_df.filter(pl.col("has_complete_dual_axis_evidence"))
    med_x = (
        float(verified["axis1_financial_access_score"].median() or 50.0)
        if verified.height
        else 50.0
    )
    med_y = (
        float(verified["axis2_resource_efficiency_score"].median() or 50.0)
        if verified.height
        else 50.0
    )

    with_quad = latest_df.with_columns(
        pl.when(
            (pl.col("axis1_financial_access_score") < med_x)
            & (pl.col("axis2_resource_efficiency_score") >= med_y)
        )
        .then(pl.lit("underserved_green_alpha"))
        .when(
            (pl.col("axis1_financial_access_score") >= med_x)
            & (pl.col("axis2_resource_efficiency_score") >= med_y)
        )
        .then(pl.lit("green_leaders"))
        .when(
            (pl.col("axis1_financial_access_score") >= med_x)
            & (pl.col("axis2_resource_efficiency_score") < med_y)
        )
        .then(pl.lit("brown_incumbents"))
        .otherwise(pl.lit("structural_priority"))
        .alias("quadrant_id")
    )

    with_labels = with_quad.with_columns(
        pl.col("quadrant_id")
        .replace_strict({k: v.display_label for k, v in QUADRANT_BY_ID.items()})
        .alias("verigreen_quadrant"),
        pl.when(~pl.col("has_complete_dual_axis_evidence"))
        .then(pl.lit("quarantined_incomplete_or_outlier"))
        .otherwise(pl.concat_str([pl.lit("eligible_"), pl.col("quadrant_id")]))
        .alias("mece_bucket_id"),
    )
    return with_labels, round(med_x, 2), round(med_y, 2)


def _compute_ranking_flip(latest_df: pl.DataFrame) -> dict[str, Any]:
    """Check whether quarantining incomplete sovereigns flips Africa priority top-10 rankings."""
    pre_rows = (
        latest_df.filter(
            pl.col("is_africa") & pl.col("axis2_resource_efficiency_score").is_not_null()
        )
        .sort("axis2_resource_efficiency_score", descending=True)
        .head(10)
        .select(
            "iso3",
            "country_name",
            "axis2_resource_efficiency_score",
            "has_complete_dual_axis_evidence",
        )
        .to_dicts()
    )
    post_rows = (
        latest_df.filter(pl.col("is_africa") & pl.col("has_complete_dual_axis_evidence"))
        .sort("axis2_resource_efficiency_score", descending=True)
        .head(10)
        .select("iso3", "country_name", "axis2_resource_efficiency_score", "quadrant_id")
        .to_dicts()
    )
    pre_order = [r["iso3"] for r in pre_rows]
    post_order = [r["iso3"] for r in post_rows]
    return {
        "africa_top10_pre_quarantine": pre_rows,
        "africa_top10_post_quarantine": post_rows,
        "ranking_flipped": pre_order != post_order,
        "dropped_incomplete_from_top10": [iso for iso in pre_order if iso not in post_order],
    }


def _verify_mece_conservation(latest_df: pl.DataFrame) -> dict[str, Any]:
    """Assert exact MECE row and population conservation across all buckets."""
    bucket_ids = [b.bucket_id for b in MECE_BUCKETS]
    counts: dict[str, int] = {}
    pop_totals: dict[str, float] = {}
    for b_id in bucket_ids:
        sub = latest_df.filter(pl.col("mece_bucket_id") == b_id)
        counts[b_id] = sub.height
        pop_totals[b_id] = float(sub["population"].fill_null(0.0).sum())

    total_rows = latest_df.height
    sum_bucket_rows = sum(counts.values())
    total_pop = float(latest_df["population"].fill_null(0.0).sum())
    sum_bucket_pop = sum(pop_totals.values())
    if abs(sum_bucket_rows - total_rows) > 1e-6 or abs(sum_bucket_pop - total_pop) > 1e-6 * max(
        total_pop, 1.0
    ):
        raise AssertionError(f"MECE conservation failed: rows {sum_bucket_rows} != {total_rows}")
    return {
        "total_sovereigns": total_rows,
        "sum_bucket_rows": sum_bucket_rows,
        "row_conservation_error": abs(sum_bucket_rows - total_rows),
        "total_population_covered": round(total_pop, 2),
        "bucket_counts": counts,
    }


def build_medallion_gold(root: Path) -> dict[str, Any]:
    """Run Silver -> Gold transformation, MECE quarantine, Ranking-Flip check, and manifests."""
    silver = build_silver_tables(root)
    gold_dir = root / "data" / "gold"
    processed_dir = root / "data" / "processed"
    bronze_dir = root / "data" / "bronze"
    gold_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    scored_panel = _compute_dual_axis_scores(silver.panel_df)
    scored_panel, med_x_panel, med_y_panel = _assign_quadrant_and_mece(scored_panel)

    # Latest year per sovereign with valid data (prefer 2024/2023 when 2025 is sparse)
    latest_raw = (
        scored_panel.filter(
            pl.col("axis1_financial_access_score").is_not_null()
            | pl.col("axis2_resource_efficiency_score").is_not_null()
        )
        .sort(["iso3", "year"])
        .group_by("iso3")
        .last()
        .rename({"year": "latest_year"})
    )
    latest_df, med_x, med_y = _assign_quadrant_and_mece(latest_raw)

    mece_audit = _verify_mece_conservation(latest_df)
    ranking_flip = _compute_ranking_flip(latest_df)

    panel_parquet = gold_dir / "macro_green_finance_panel.parquet"
    latest_parquet = gold_dir / "country_latest_quadrant.parquet"
    latest_json = processed_dir / "country_latest_quadrant.json"
    exec_json = gold_dir / "executive_metrics.json"
    quality_json = processed_dir / "data_quality_report.json"

    scored_panel.write_parquet(panel_parquet)
    latest_df.write_parquet(latest_parquet)
    latest_records = latest_df.sort("iso3").to_dicts()
    latest_json.write_text(json.dumps(latest_records, indent=2) + "\n", encoding="utf-8")

    verified_df = latest_df.filter(pl.col("has_complete_dual_axis_evidence"))
    quad_counts = {
        q_id: verified_df.filter(pl.col("quadrant_id") == q_id).height for q_id in QUADRANT_BY_ID
    }
    africa_verified = verified_df.filter(pl.col("is_africa"))
    africa_quad_counts = {
        q_id: africa_verified.filter(pl.col("quadrant_id") == q_id).height
        for q_id in QUADRANT_BY_ID
    }

    gated_dropins = inspect_gated_dropins(bronze_dir, root=root)
    quality_report: dict[str, Any] = {
        "generated_utc": datetime.now(UTC).isoformat(),
        "analytical_grain": "country_year (macro sovereign benchmarks; never metered firm emissions)",
        "used_sample_fallback": silver.used_sample_fallback,
        "panel_rows": scored_panel.height,
        "panel_median_thresholds": {"axis1_access": med_x_panel, "axis2_efficiency": med_y_panel},
        "latest_sovereigns_total": latest_df.height,
        "verified_sovereigns_count": verified_df.height,
        "quarantined_sovereigns_count": mece_audit["bucket_counts"][
            "quarantined_incomplete_or_outlier"
        ],
        "latest_median_thresholds": {"axis1_access": med_x, "axis2_efficiency": med_y},
        "quadrant_counts_global": quad_counts,
        "quadrant_counts_africa": africa_quad_counts,
        "mece_conservation": mece_audit,
        "ranking_flip_check": ranking_flip,
        "findex_alignment_breakdown": {
            row["findex_alignment_tag"]: row["len"]
            for row in scored_panel.group_by("findex_alignment_tag").len().to_dicts()
        },
        "silver_defects_summary": silver.defect_catalog_df.to_dicts(),
        "gated_dropin_status": gated_dropins,
    }
    quality_json.write_text(json.dumps(quality_report, indent=2) + "\n", encoding="utf-8")

    executive_metrics: dict[str, Any] = {
        "schema_version": "1.0",
        "author": "Gabriel Okundaye, David Somenu, Nurudeen Akosile",
        "generated_utc": quality_report["generated_utc"],
        "headline_kpis": {
            "verified_sovereigns_count": verified_df.height,
            "quarantined_sovereigns_count": quality_report["quarantined_sovereigns_count"],
            "underserved_green_alpha_global_count": quad_counts["underserved_green_alpha"],
            "underserved_green_alpha_africa_count": africa_quad_counts["underserved_green_alpha"],
            "africa_verified_count": africa_verified.height,
            "mean_africa_ember_gco2_per_kwh": round(
                float(africa_verified["ext_ember_gco2_per_kwh"].mean() or 0.0), 2
            ),
            "mean_africa_findex_account_pct": round(
                float(africa_verified["findex_account_pct"].mean() or 0.0), 2
            ),
        },
        "quadrant_counts_global": quad_counts,
        "quadrant_counts_africa": africa_quad_counts,
        "forensic_meta": {
            "mece_conservation": mece_audit,
            "ranking_flip_check": ranking_flip,
            "gated_dropin_status": gated_dropins,
        },
    }
    exec_json.write_text(json.dumps(executive_metrics, indent=2) + "\n", encoding="utf-8")

    artifact_paths = [
        silver_path
        for silver_path in (
            root / "data" / "silver" / "macro_panel_silver.parquet",
            root / "data" / "silver" / "macro_aggregates.parquet",
            root / "data" / "silver" / "data_defect_catalog.parquet",
            panel_parquet,
            latest_parquet,
            latest_json,
            exec_json,
            quality_json,
        )
        if silver_path.is_file()
    ]
    bronze_manifest_path = bronze_dir / "_manifest.json"
    bronze_manifest = (
        json.loads(bronze_manifest_path.read_text(encoding="utf-8"))
        if bronze_manifest_path.is_file()
        else {}
    )
    global_manifest = {
        "schema_version": "1.0",
        "author": "Gabriel Okundaye, David Somenu, Nurudeen Akosile",
        "generated_utc": quality_report["generated_utc"],
        "bronze": bronze_manifest,
        "artifacts": [
            {
                "path": p.relative_to(root).as_posix(),
                "sha256": sha256_file(p),
                "size_bytes": p.stat().st_size,
            }
            for p in artifact_paths
        ],
    }
    (root / "data" / "DATA_MANIFEST.json").write_text(
        json.dumps(global_manifest, indent=2) + "\n", encoding="utf-8"
    )
    return quality_report
