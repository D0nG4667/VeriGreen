"""Single ReportContext hydrated once from governed Gold metrics and eval results."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verigreen_domain.schemas import ML_FEATURE_DISPLAY_NAMES, QUADRANT_BY_ID, TEAM_AUTHORS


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
    ) -> ReportContext:
        """Build a complete ReportContext from nested SSOT JSONs or flat dict inputs."""
        m = dict(metrics or {})
        ml = dict(ml_report or {})
        sh = dict(shap_summary or {})
        ont = dict(ontology_eval or {})

        kpis = dict(m.get("headline_kpis") or {})
        forensic = dict(m.get("forensic_meta") or {})
        mece = dict(forensic.get("mece_conservation") or {})
        rflip = dict(forensic.get("ranking_flip_check") or {})
        bucket_counts = dict(mece.get("bucket_counts") or {})

        global_quads = {
            str(k): int(v) for k, v in dict(m.get("quadrant_counts_global") or {}).items()
        }
        africa_quads = {
            str(k): int(v) for k, v in dict(m.get("quadrant_counts_africa") or {}).items()
        }

        axis1 = dict(ml.get("axis1_lightgbm") or ml.get("axis1") or {})
        a1_sg = dict(axis1.get("stratified_group_kfold") or {})
        a1_core = dict(a1_sg.get("core_only") or a1_sg.get("core") or {})
        a1_enr = dict(a1_sg.get("core_plus_external") or {})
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
            for row in list(items or [])[:5]:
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

        raw_reasons = list(forensic.get("quarantine_reasons") or [])
        if not raw_reasons and bucket_counts:
            for bid, cnt in bucket_counts.items():
                raw_reasons.append({"reason_id": bid, "count": int(cnt)})
        for gated in list(forensic.get("gated_dropin_status") or []):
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
            title="Live Partner Sandbox and Receipt OCR Calibration",
            owner="Risk and Partnerships",
            deliverable=f"Pilot {ctx.underserved_green_alpha_africa_count} verified African Alpha markets with mobile receipt capture.",
            target_kpi="Zero false approvals on forged bills; <12s triage latency.",
        ),
        RoadmapPhase(
            horizon="Days 31-60",
            title="Core Banking Webhook and Hash-Chain Audit Anchor",
            owner="Platform and Compliance",
            deliverable="Attach SHA-256 REA ledger export and Z3 unsat-core remediation slips to core loan origination.",
            target_kpi="100% deterministic Z3 covenant traceability on all credit committee files.",
        ),
        RoadmapPhase(
            horizon="Days 61-90",
            title="DFI Concessional Liquidity and Scope 3 Portfolio Rollout",
            owner="CFO and Green Treasury",
            deliverable="Scale verified working-capital lines across retail MSMEs and clean-cooking/solar suppliers.",
            target_kpi=f"Track verified kWh saved at {ctx.mean_africa_ember_gco2_per_kwh:.0f} gCO2e/kWh grid baseline.",
        ),
    )
