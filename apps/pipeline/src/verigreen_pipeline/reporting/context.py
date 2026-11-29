"""Single ReportContext hydrated once from governed Gold metrics and eval results."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verigreen_domain.schemas import ML_FEATURE_DISPLAY_NAMES, QUADRANT_BY_ID, TEAM_AUTHORS
from verigreen_domain.skeptic.rules import SKEPTIC_RULE_SUMMARIES

DIESEL_KG_CO2E_PER_LITER = 2.68


@dataclass(frozen=True)
class PortfolioBorrower:
    """Typed borrower fixture shared across workbook, PDFs, Pitch Deck, and Notebook 06."""

    case_id: str
    principal_usd: int
    verified_monthly_revenue_usd: int
    green_score: int
    diesel_liters_displaced: int


MODELLED_PORTFOLIO: tuple[PortfolioBorrower, ...] = (
    PortfolioBorrower("MSME-LAGOS-SOLAR", 8500, 5200, 84, 180),
    PortfolioBorrower("MSME-NAIROBI-COLDCHAIN", 12000, 7400, 81, 240),
    PortfolioBorrower("MSME-ACCRA-TEXTILE", 6500, 4100, 68, 110),
    PortfolioBorrower("MSME-KAMPALA-MILL", 9000, 5600, 74, 150),
)


def compute_portfolio_rows(
    portfolio: tuple[PortfolioBorrower, ...] = MODELLED_PORTFOLIO,
    diesel_factor: float = DIESEL_KG_CO2E_PER_LITER,
) -> tuple[dict[str, Any], ...]:
    """Compute Z3-aligned linear green discounts, savings, and avoided CO2e per borrower."""
    rows: list[dict[str, Any]] = []
    for item in portfolio:
        discount_bps = 0 if item.green_score < 55 else min(450, int((item.green_score - 55) * 10))
        monthly_savings_usd = round(item.principal_usd * (discount_bps / 10000.0) / 12.0, 2)
        monthly_co2_kg = round(item.diesel_liters_displaced * diesel_factor, 2)
        rows.append(
            {
                "case_id": item.case_id,
                "principal_usd": item.principal_usd,
                "verified_monthly_revenue_usd": item.verified_monthly_revenue_usd,
                "green_score": item.green_score,
                "diesel_liters_displaced": item.diesel_liters_displaced,
                "discount_bps": discount_bps,
                "monthly_savings_usd": monthly_savings_usd,
                "monthly_co2_kg": monthly_co2_kg,
            }
        )
    return tuple(rows)


def _default_skeptic_rules() -> tuple[dict[str, Any], ...]:
    return tuple(
        {"rule_id": rid, "verdict_effect": eff, "check_description": desc}
        for rid, eff, desc in SKEPTIC_RULE_SUMMARIES
    )


@dataclass(frozen=True)
class RoadmapPhase:
    """Single execution roadmap milestone shared across PDFs, slides, and docs."""

    horizon: str
    title: str
    owner: str
    deliverable: str
    target_kpi: str


def _first_present(*values: Any, default: Any = 0) -> Any:
    for val in values:
        if val is not None:
            return val
    return default


@dataclass(frozen=True)
class ReportContext:
    """Immutable report state hydrated from executive_metrics.json and ML/eval artifacts."""

    author: str
    generated_utc: str
    total_sovereigns: int
    verified_sovereigns_count: int
    quarantined_sovereigns_count: int
    africa_verified_count: int
    underserved_green_alpha_global_count: int
    underserved_green_alpha_africa_count: int
    mean_africa_ember_gco2_per_kwh: float
    mean_africa_findex_account_pct: float
    total_population_covered: float
    mece_conservation_error: float
    quadrant_counts_global: dict[str, int] = field(default_factory=dict)
    quadrant_counts_africa: dict[str, int] = field(default_factory=dict)
    ranking_flipped: bool = False
    top3_africa_pre_quarantine: tuple[dict[str, Any], ...] = ()
    top3_africa_post_quarantine: tuple[dict[str, Any], ...] = ()
    quarantine_reasons: tuple[dict[str, Any], ...] = ()
    axis1_core_roc_auc: float = 0.0
    axis1_enriched_roc_auc: float = 0.0
    axis1_core_pr_auc: float = 0.0
    axis1_enriched_pr_auc: float = 0.0
    axis1_core_brier: float = 0.0
    axis1_enriched_brier: float = 0.0
    axis1_africa_gap: float = 0.0
    axis1_income_gap: float = 0.0
    axis2_core_rmse: float = 0.0
    axis2_enriched_rmse: float = 0.0
    axis2_core_r2: float = 0.0
    axis2_enriched_r2: float = 0.0
    axis1_max_additivity_error: float = 0.0
    axis2_max_additivity_error: float = 0.0
    shap_top_axis1: tuple[dict[str, Any], ...] = ()
    shap_top_axis2: tuple[dict[str, Any], ...] = ()
    ontology_control_exact: float = 0.0
    ontology_treatment_exact: float = 0.0
    ontology_control_refusal: float = 0.0
    ontology_treatment_refusal: float = 0.0
    ontology_total_questions: int = 0
    panel_rows: int = 0
    latest_threshold_axis1: float = 0.0
    latest_threshold_axis2: float = 0.0
    africa_top10_pre_quarantine: tuple[dict[str, Any], ...] = ()
    africa_top10_post_quarantine: tuple[dict[str, Any], ...] = ()
    findex_alignment_breakdown: dict[str, int] = field(default_factory=dict)
    silver_defects_summary: tuple[dict[str, Any], ...] = ()
    gated_dropin_status: tuple[dict[str, Any], ...] = ()
    bronze_open_sources: tuple[dict[str, Any], ...] = ()
    axis1_calibration_bins: tuple[dict[str, Any], ...] = ()
    axis1_fairness_subgroups: dict[str, Any] = field(default_factory=dict)
    axis1_kfold_roc_auc: float = 0.0
    axis1_core_kfold_roc_auc: float = 0.0
    axis1_core_accuracy: float = 0.0
    axis1_enriched_accuracy: float = 0.0
    axis1_core_f1: float = 0.0
    axis1_enriched_f1: float = 0.0
    axis2_kfold_rmse: float = 0.0
    axis2_core_kfold_rmse: float = 0.0
    axis2_core_mae: float = 0.0
    axis2_enriched_mae: float = 0.0
    axis2_group_core_r2: float = 0.0
    axis2_group_enriched_r2: float = 0.0
    axis1_n_countries: int = 0
    axis2_n_countries: int = 0
    axis1_n_rows: int = 0
    axis2_n_rows: int = 0
    axis1_core_feature_count: int = 0
    axis1_enriched_feature_count: int = 0
    axis2_core_feature_count: int = 0
    axis2_enriched_feature_count: int = 0
    gold_eval_total_cases: int = 0
    gold_eval_row_averages: dict[str, float] = field(default_factory=dict)
    gold_eval_summary_metrics: dict[str, float] = field(default_factory=dict)
    ontology_cases: tuple[dict[str, Any], ...] = ()
    portfolio_rows: tuple[dict[str, Any], ...] = field(default_factory=compute_portfolio_rows)
    skeptic_rules: tuple[dict[str, Any], ...] = field(default_factory=_default_skeptic_rules)
    raw_metrics: dict[str, Any] = field(default_factory=dict)

    @property
    def verified_share_pct(self) -> float:
        """Share of total sovereigns retained after forensic quarantine."""
        if self.total_sovereigns <= 0:
            return 0.0
        return round(100.0 * self.verified_sovereigns_count / self.total_sovereigns, 2)

    @property
    def quarantined_share_pct(self) -> float:
        """Share of total sovereigns placed into explicit quarantine."""
        if self.total_sovereigns <= 0:
            return 0.0
        return round(100.0 * self.quarantined_sovereigns_count / self.total_sovereigns, 2)

    @property
    def africa_alpha_share_pct(self) -> float:
        """Share of verified African sovereigns in Underserved Green Alpha."""
        if self.africa_verified_count <= 0:
            return 0.0
        return round(
            100.0 * self.underserved_green_alpha_africa_count / self.africa_verified_count,
            2,
        )

    @classmethod
    def from_metrics(
        cls,
        metrics: Mapping[str, Any] | None,
        ml_report: Mapping[str, Any] | None = None,
        shap_summary: Mapping[str, Any] | None = None,
        ontology_eval: Mapping[str, Any] | None = None,
        *,
        quality_report: Mapping[str, Any] | None = None,
        bronze_manifest: Mapping[str, Any] | None = None,
        gold_eval: Mapping[str, Any] | None = None,
    ) -> ReportContext:
        """Build a complete ReportContext from nested SSOT JSONs or flat dict inputs."""
        m = dict(metrics or {})
        ml = dict(ml_report or {})
        sh = dict(shap_summary or {})
        ont = dict(ontology_eval or {})
        dq = dict(quality_report or {})
        bm = dict(bronze_manifest or {})
        ge = dict(gold_eval or {})

        kpis = dict(m.get("headline_kpis") or {})
        forensic = dict(m.get("forensic_meta") or {})
        mece = dict(forensic.get("mece_conservation") or dq.get("mece_conservation") or {})
        rflip = dict(forensic.get("ranking_flip_check") or dq.get("ranking_flip_check") or {})
        bucket_counts = dict(mece.get("bucket_counts") or {})

        global_quads = {
            str(k): int(v) for k, v in dict(m.get("quadrant_counts_global") or {}).items()
        }
        africa_quads = {
            str(k): int(v) for k, v in dict(m.get("quadrant_counts_africa") or {}).items()
        }

        axis1 = dict(ml.get("axis1_lightgbm") or ml.get("axis1") or {})
        a1_sg = dict(axis1.get("stratified_group_kfold") or {})
        a1_kf = dict(axis1.get("stratified_kfold") or {})
        a1_core = dict(a1_sg.get("core_only") or a1_sg.get("core") or {})
        a1_enr = dict(a1_sg.get("core_plus_external") or {})
        a1_kf_core = dict(a1_kf.get("core_only") or a1_kf.get("core") or {})
        a1_kf_enr = dict(a1_kf.get("core_plus_external") or {})
        a1_fair = dict(axis1.get("fairness_subgroups") or axis1.get("fairness_slice_summary") or {})

        axis2 = dict(ml.get("axis2_xgboost") or ml.get("axis2") or {})
        a2_gk = dict(axis2.get("group_kfold") or {})
        a2_sk = dict(axis2.get("standard_kfold") or {})
        a2_core = dict(a2_gk.get("core_only") or a2_gk.get("core") or {})
        a2_enr = dict(a2_gk.get("core_plus_external") or {})
        a2_sk_core = dict(a2_sk.get("core_only") or a2_sk.get("core") or {})
        a2_sk_enr = dict(a2_sk.get("core_plus_external") or {})

        def _fmt_drivers(items: Any) -> tuple[dict[str, Any], ...]:
            out: list[dict[str, Any]] = []
            for row in list(items or [])[:8]:
                feat = str(row.get("feature", ""))
                out.append(
                    {
                        "feature": feat,
                        "label": str(
                            row.get("display_name") or ML_FEATURE_DISPLAY_NAMES.get(feat, feat)
                        ),
                        "mean_abs_shap": float(row.get("mean_abs_shap", 0.0)),
                    }
                )
            return tuple(out)

        gated_status = list(
            dq.get("gated_dropin_status")
            or forensic.get("gated_dropin_status")
            or bm.get("gated_dropins")
            or []
        )

        raw_reasons = list(forensic.get("quarantine_reasons") or [])
        if not raw_reasons and bucket_counts:
            for bid, cnt in bucket_counts.items():
                raw_reasons.append({"reason_id": bid, "count": int(cnt)})
        for gated in gated_status:
            if str(gated.get("status", "")) == "AWAITING_MANUAL_DROPIN":
                raw_reasons.append(
                    {
                        "reason_id": f"gated_{gated.get('dataset_id', 'dataset')}",
                        "count": int(gated.get("row_count", 0)),
                    }
                )

        pre_top = list(
            rflip.get("africa_top10_pre_quarantine")
            or forensic.get("top3_africa_pre_quarantine")
            or []
        )
        post_top = list(
            rflip.get("africa_top10_post_quarantine")
            or forensic.get("top3_africa_post_quarantine")
            or []
        )
        thresholds = dict(
            dq.get("latest_median_thresholds") or m.get("latest_median_thresholds") or {}
        )
        findex_breakdown = {
            str(k): int(v)
            for k, v in dict(
                dq.get("findex_alignment_breakdown")
                or forensic.get("findex_alignment_breakdown")
                or {}
            ).items()
        }
        silver_defects = tuple(
            dict(r)
            for r in list(
                dq.get("silver_defects_summary") or forensic.get("silver_defects_summary") or []
            )
        )
        open_sources = tuple(dict(r) for r in list(bm.get("open_sources") or []))
        cal_bins = tuple(dict(r) for r in list(axis1.get("calibration_bins") or []))
        ont_cases = tuple(dict(r) for r in list(ont.get("cases") or []))
        gold_avgs = {str(k): float(v) for k, v in dict(ge.get("row_averages") or {}).items()}
        gold_sum = {str(k): float(v) for k, v in dict(ge.get("summary_metrics") or {}).items()}

        return cls(
            author=TEAM_AUTHORS,
            generated_utc=str(m.get("generated_utc") or datetime.now(UTC).isoformat()),
            total_sovereigns=int(
                _first_present(mece.get("total_sovereigns"), m.get("total_sovereigns"), default=0)
            ),
            verified_sovereigns_count=int(
                _first_present(
                    kpis.get("verified_sovereigns_count"),
                    m.get("verified_sovereigns_count"),
                    default=0,
                )
            ),
            quarantined_sovereigns_count=int(
                _first_present(
                    kpis.get("quarantined_sovereigns_count"),
                    m.get("quarantined_sovereigns_count"),
                    default=0,
                )
            ),
            africa_verified_count=int(
                _first_present(
                    kpis.get("africa_verified_count"),
                    m.get("africa_verified_count"),
                    default=0,
                )
            ),
            underserved_green_alpha_global_count=int(
                _first_present(
                    kpis.get("underserved_green_alpha_global_count"),
                    m.get("underserved_green_alpha_global_count"),
                    default=0,
                )
            ),
            underserved_green_alpha_africa_count=int(
                _first_present(
                    kpis.get("underserved_green_alpha_africa_count"),
                    m.get("underserved_green_alpha_africa_count"),
                    default=0,
                )
            ),
            mean_africa_ember_gco2_per_kwh=float(
                _first_present(
                    kpis.get("mean_africa_ember_gco2_per_kwh"),
                    m.get("mean_africa_ember_gco2_per_kwh"),
                    default=0.0,
                )
            ),
            mean_africa_findex_account_pct=float(
                _first_present(
                    kpis.get("mean_africa_findex_account_pct"),
                    m.get("mean_africa_findex_account_pct"),
                    default=0.0,
                )
            ),
            total_population_covered=float(
                _first_present(
                    mece.get("total_population_covered"),
                    m.get("total_population_covered"),
                    default=0.0,
                )
            ),
            mece_conservation_error=float(
                _first_present(
                    mece.get("row_conservation_error"),
                    m.get("mece_conservation_error"),
                    default=0.0,
                )
            ),
            quadrant_counts_global=global_quads,
            quadrant_counts_africa=africa_quads,
            ranking_flipped=bool(
                _first_present(
                    rflip.get("ranking_flipped"),
                    forensic.get("ranking_flipped"),
                    default=False,
                )
            ),
            top3_africa_pre_quarantine=tuple(pre_top[:3]),
            top3_africa_post_quarantine=tuple(post_top[:3]),
            quarantine_reasons=tuple(raw_reasons),
            axis1_core_roc_auc=float(a1_core.get("roc_auc", 0.0)),
            axis1_enriched_roc_auc=float(a1_enr.get("roc_auc", 0.0)),
            axis1_core_pr_auc=float(a1_core.get("pr_auc", 0.0)),
            axis1_enriched_pr_auc=float(a1_enr.get("pr_auc", 0.0)),
            axis1_core_brier=float(a1_core.get("brier_score", 0.0)),
            axis1_enriched_brier=float(a1_enr.get("brier_score", 0.0)),
            axis1_africa_gap=float(
                _first_present(
                    a1_fair.get("demographic_parity_gap_africa_minus_non_africa"),
                    a1_fair.get("africa_minus_non_africa_gap"),
                    default=0.0,
                )
            ),
            axis1_income_gap=float(
                _first_present(
                    a1_fair.get("demographic_parity_gap_lower_minus_higher_income"),
                    a1_fair.get("lower_minus_higher_income_gap"),
                    default=0.0,
                )
            ),
            axis2_core_rmse=float(a2_core.get("rmse", 0.0)),
            axis2_enriched_rmse=float(a2_enr.get("rmse", 0.0)),
            axis2_core_r2=float(a2_sk_core.get("r2", 0.0)),
            axis2_enriched_r2=float(a2_sk_enr.get("r2", 0.0)),
            axis1_max_additivity_error=float(sh.get("axis1_max_additivity_error", 0.0)),
            axis2_max_additivity_error=float(sh.get("axis2_max_additivity_error", 0.0)),
            shap_top_axis1=_fmt_drivers(sh.get("axis1_global_importance") or sh.get("axis1_top5")),
            shap_top_axis2=_fmt_drivers(sh.get("axis2_global_importance") or sh.get("axis2_top5")),
            ontology_control_exact=float(ont.get("control_exact_match", 0.0)),
            ontology_treatment_exact=float(ont.get("treatment_exact_match", 0.0)),
            ontology_control_refusal=float(ont.get("control_unanswerable_refusal", 0.0)),
            ontology_treatment_refusal=float(ont.get("treatment_unanswerable_refusal", 0.0)),
            ontology_total_questions=int(ont.get("total_questions", 0)),
            panel_rows=int(_first_present(dq.get("panel_rows"), m.get("panel_rows"), default=0)),
            latest_threshold_axis1=float(thresholds.get("axis1_access", 0.0)),
            latest_threshold_axis2=float(thresholds.get("axis2_efficiency", 0.0)),
            africa_top10_pre_quarantine=tuple(pre_top[:10]),
            africa_top10_post_quarantine=tuple(post_top[:10]),
            findex_alignment_breakdown=findex_breakdown,
            silver_defects_summary=silver_defects,
            gated_dropin_status=tuple(dict(r) for r in gated_status),
            bronze_open_sources=open_sources,
            axis1_calibration_bins=cal_bins,
            axis1_fairness_subgroups=a1_fair,
            axis1_kfold_roc_auc=float(a1_kf_enr.get("roc_auc", 0.0)),
            axis1_core_kfold_roc_auc=float(a1_kf_core.get("roc_auc", 0.0)),
            axis1_core_accuracy=float(a1_core.get("accuracy", 0.0)),
            axis1_enriched_accuracy=float(a1_enr.get("accuracy", 0.0)),
            axis1_core_f1=float(a1_core.get("f1", 0.0)),
            axis1_enriched_f1=float(a1_enr.get("f1", 0.0)),
            axis2_kfold_rmse=float(a2_sk_enr.get("rmse", 0.0)),
            axis2_core_kfold_rmse=float(a2_sk_core.get("rmse", 0.0)),
            axis2_core_mae=float(a2_core.get("mae", 0.0)),
            axis2_enriched_mae=float(a2_enr.get("mae", 0.0)),
            axis2_group_core_r2=float(a2_core.get("r2", 0.0)),
            axis2_group_enriched_r2=float(a2_enr.get("r2", 0.0)),
            axis1_n_countries=int(axis1.get("n_countries", 0)),
            axis2_n_countries=int(axis2.get("n_countries", 0)),
            axis1_n_rows=int(a1_enr.get("n_rows", 0)),
            axis2_n_rows=int(a2_enr.get("n_rows", 0)),
            axis1_core_feature_count=len(list(axis1.get("core_features") or [])),
            axis1_enriched_feature_count=len(list(axis1.get("enriched_features") or [])),
            axis2_core_feature_count=len(list(axis2.get("core_features") or [])),
            axis2_enriched_feature_count=len(list(axis2.get("enriched_features") or [])),
            gold_eval_total_cases=int(ge.get("total_cases", 0)),
            gold_eval_row_averages=gold_avgs,
            gold_eval_summary_metrics=gold_sum,
            ontology_cases=ont_cases,
            portfolio_rows=compute_portfolio_rows(),
            skeptic_rules=_default_skeptic_rules(),
            raw_metrics=m,
        )

    @classmethod
    def load_default(cls, root: Path | None = None) -> ReportContext:
        """Load default governed JSON artifacts from the repository root."""
        base = root or Path(__file__).resolve().parents[5]

        def _read_json(path: Path) -> dict[str, Any]:
            if not path.exists():
                return {}
            return dict(json.loads(path.read_text(encoding="utf-8")))

        return cls.from_metrics(
            metrics=_read_json(base / "data" / "gold" / "executive_metrics.json"),
            ml_report=_read_json(base / "data" / "processed" / "ml_evaluation_report.json"),
            shap_summary=_read_json(base / "data" / "processed" / "shap_summary.json"),
            ontology_eval=_read_json(
                base / "packages" / "verigreen-evals" / "results" / "ontology_eval_results.json"
            ),
            quality_report=_read_json(base / "data" / "processed" / "data_quality_report.json"),
            bronze_manifest=_read_json(base / "data" / "bronze" / "_manifest.json"),
            gold_eval=_read_json(
                base / "packages" / "verigreen-evals" / "results" / "gold_eval_results.json"
            ),
        )

    def quadrant_label(self, quadrant_id: str) -> str:
        """Resolve typed quadrant label safely without substring hacks."""
        spec = QUADRANT_BY_ID.get(quadrant_id)
        return spec.display_label if spec is not None else quadrant_id


def build_roadmap_phases(ctx: ReportContext) -> tuple[RoadmapPhase, ...]:
    """Return consistent post-hackathon deployment roadmap milestones."""
    return (
        RoadmapPhase(
            horizon="Days 1-30",
            title="Pilot Sandbox, Better Auth RBAC and MinIO/S3 Capture",
            owner="Risk, Platform and Security",
            deliverable=(
                f"Pilot {ctx.underserved_green_alpha_africa_count} verified African Alpha markets; "
                "enable Better Auth JWKS roles and MinIO/S3 presigned binary receipt storage alongside zero-key replay."
            ),
            target_kpi="Zero false approvals on forged bills; 100% SHA-256 proof archival; <12s triage latency.",
        ),
        RoadmapPhase(
            horizon="Days 31-60",
            title="Core Banking Webhook, WORM Storage and REA Audit Anchor",
            owner="Platform and Compliance",
            deliverable=(
                "Attach SHA-256 REA ledger export, Z3 unsat-core remediation slips, and KMS-encrypted S3/R2 "
                "object retention to core loan origination."
            ),
            target_kpi="100% deterministic Z3 covenant and raw binary traceability on credit committee files.",
        ),
        RoadmapPhase(
            horizon="Days 61-90",
            title="DFI Concessional Liquidity and Scope 3 Portfolio Rollout",
            owner="CFO and Green Treasury",
            deliverable="Scale verified working-capital lines across retail MSMEs and clean-cooking/solar suppliers.",
            target_kpi=f"Track verified kWh saved at {ctx.mean_africa_ember_gco2_per_kwh:.0f} gCO2e/kWh grid baseline.",
        ),
    )
