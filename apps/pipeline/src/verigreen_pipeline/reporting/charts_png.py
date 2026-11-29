"""High-DPI Matplotlib PNG chart suite bound strictly to VERIGREEN_PALETTE."""

from __future__ import annotations

from pathlib import Path

import matplotlib

if "inline" not in matplotlib.get_backend().lower():
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from verigreen_domain.policy.z3_gate import MAX_GREEN_DISCOUNT_BPS
from verigreen_domain.schemas import QUADRANT_BY_ID
from verigreen_domain.viz.theme import VERIGREEN_PALETTE
from verigreen_pipeline.reporting.context import ReportContext


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": VERIGREEN_PALETTE["canvas_white"],
            "axes.facecolor": VERIGREEN_PALETTE["canvas_white"],
            "axes.edgecolor": VERIGREEN_PALETTE["border_200"],
            "axes.labelcolor": VERIGREEN_PALETTE["ink_900"],
            "text.color": VERIGREEN_PALETTE["ink_900"],
            "xtick.color": VERIGREEN_PALETTE["ink_600"],
            "ytick.color": VERIGREEN_PALETTE["ink_600"],
            "font.sans-serif": ["DejaVu Sans", "Arial"],
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def _save_fig(fig: plt.Figure, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def _render_slide04_mece(ctx: ReportContext, out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    labels = ["Total Pool", "Quarantined", "Verified Pool", "Global Alpha", "Africa Alpha"]
    values = [
        ctx.total_sovereigns,
        ctx.quarantined_sovereigns_count,
        ctx.verified_sovereigns_count,
        ctx.underserved_green_alpha_global_count,
        ctx.underserved_green_alpha_africa_count,
    ]
    colors = [
        VERIGREEN_PALETTE["forest_950"],
        VERIGREEN_PALETTE["danger_600"],
        VERIGREEN_PALETTE["emerald_700"],
        VERIGREEN_PALETTE["amber_500"],
        VERIGREEN_PALETTE["emerald_500"],
    ]
    bars = ax.bar(labels, values, color=colors, width=0.58)
    ax.set_title("MECE Sovereign Quarantine Funnel", fontsize=12, fontweight="bold", pad=10)
    ax.set_ylabel("Sovereign Count")
    ax.set_ylim(0, max(values + [1]) * 1.18)
    ax.tick_params(axis="x", labelsize=8.5)
    for bar, val in zip(bars, values, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max(values + [1]) * 0.025,
            f"{val}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )
    return _save_fig(fig, out_path)


def _render_slide05_quadrants(ctx: ReportContext, out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    order = (
        "underserved_green_alpha",
        "green_leaders",
        "brown_incumbents",
        "structural_priority",
    )
    labels = [QUADRANT_BY_ID[q].display_label.replace(" ", "\n", 1) for q in order]
    global_vals = [ctx.quadrant_counts_global.get(q, 0) for q in order]
    africa_vals = [ctx.quadrant_counts_africa.get(q, 0) for q in order]
    x = np.arange(len(order))
    width = 0.36
    b1 = ax.bar(
        x - width / 2,
        global_vals,
        width,
        label="Global Verified",
        color=VERIGREEN_PALETTE["forest_900"],
    )
    b2 = ax.bar(
        x + width / 2,
        africa_vals,
        width,
        label="Africa Verified",
        color=VERIGREEN_PALETTE["amber_500"],
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Verified Sovereigns")
    ax.set_title(
        "4-Quadrant Capital Allocation Distribution", fontsize=12, fontweight="bold", pad=10
    )
    ax.legend(frameon=False, fontsize=9)
    max_v = max(global_vals + africa_vals + [1])
    ax.set_ylim(0, max_v * 1.18)
    for bar in [*b1, *b2]:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            h + max_v * 0.02,
            f"{int(h)}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    return _save_fig(fig, out_path)


def _render_slide06_africa_top10(ctx: ReportContext, out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    rows = list(ctx.africa_top10_post_quarantine[:10]) or [
        {"iso3": "N/A", "axis2_resource_efficiency_score": 0.0}
    ]
    rows_rev = list(reversed(rows))
    labels = [f"{r.get('iso3', 'N/A')}" for r in rows_rev]
    scores = [float(r.get("axis2_resource_efficiency_score", 0.0)) for r in rows_rev]
    n = len(rows_rev)
    colors = [
        VERIGREEN_PALETTE["emerald_700"] if idx >= n - 3 else VERIGREEN_PALETTE["amber_500"]
        for idx in range(n)
    ]
    bars = ax.barh(labels, scores, color=colors, height=0.65)
    ax.set_xlim(0, 105)
    ax.set_xlabel("SDG 12 Resource Efficiency Score (/100)")
    ax.set_title(
        "Africa Top 10 Post-Quarantine Verified Sovereigns",
        fontsize=11.5,
        fontweight="bold",
        pad=10,
    )
    for bar, val in zip(bars, scores, strict=True):
        ax.text(
            val + 1.5, bar.get_y() + bar.get_height() / 2.0, f"{val:.1f}", va="center", fontsize=8.5
        )
    return _save_fig(fig, out_path)


def _render_slide07_ml_shap(ctx: ReportContext, out_path: Path) -> Path:
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(7.0, 4.0))
    ablation_labels = ["Axis 1\nCore", "Axis 1\nEnriched", "Onto.\nControl", "Onto.\nTreat."]
    ablation_vals = [
        ctx.axis1_core_roc_auc * 100.0,
        ctx.axis1_enriched_roc_auc * 100.0,
        ctx.ontology_control_exact * 100.0,
        ctx.ontology_treatment_exact * 100.0,
    ]
    ab_colors = [
        VERIGREEN_PALETTE["slate_500"],
        VERIGREEN_PALETTE["emerald_700"],
        VERIGREEN_PALETTE["danger_600"],
        VERIGREEN_PALETTE["forest_900"],
    ]
    b_l = ax_l.bar(ablation_labels, ablation_vals, color=ab_colors, width=0.58)
    ax_l.set_ylim(0, 115)
    ax_l.set_ylabel("Accuracy / ROC-AUC (%)")
    ax_l.set_title("Ablation & Ontology Lift", fontsize=10.5, fontweight="bold")
    ax_l.tick_params(axis="x", labelsize=8)
    for bar, val in zip(b_l, ablation_vals, strict=True):
        ax_l.text(
            bar.get_x() + bar.get_width() / 2.0, val + 2.5, f"{val:.1f}%", ha="center", fontsize=8
        )

    shaps = list(ctx.shap_top_axis1[:5]) or [{"label": "No Axis 1 SHAP", "mean_abs_shap": 0.0}]
    shaps_rev = list(reversed(shaps))
    s_labels = [str(r.get("label") or r.get("feature", ""))[:24] for r in shaps_rev]
    s_vals = [float(r.get("mean_abs_shap", 0.0)) for r in shaps_rev]
    b_r = ax_r.barh(s_labels, s_vals, color=VERIGREEN_PALETTE["emerald_500"], height=0.6)
    ax_r.set_xlabel("Mean |SHAP| (Axis 1)")
    ax_r.set_title("Top 5 Anti-Leakage Drivers", fontsize=10.5, fontweight="bold")
    ax_r.tick_params(axis="y", labelsize=8)
    max_s = max(s_vals + [0.1])
    ax_r.set_xlim(0, max_s * 1.28)
    for bar, val in zip(b_r, s_vals, strict=True):
        ax_r.text(
            val + max_s * 0.03,
            bar.get_y() + bar.get_height() / 2.0,
            f"{val:.2f}",
            va="center",
            fontsize=8,
        )

    fig.tight_layout(w_pad=2.2)
    return _save_fig(fig, out_path)


def _render_slide08_z3_curve(ctx: ReportContext, out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    scores = np.arange(35, 101, 1)
    discounts = np.where(
        scores < 55, 0, np.minimum(MAX_GREEN_DISCOUNT_BPS, ((scores - 55) * 10).astype(int))
    )
    ax.plot(
        scores,
        discounts,
        color=VERIGREEN_PALETTE["emerald_700"],
        linewidth=2.6,
        label="Green Discount (bps)",
    )
    ax.axvspan(35, 55, color=VERIGREEN_PALETTE["surface_50"], alpha=0.9)
    ax.axvline(
        55,
        color=VERIGREEN_PALETTE["danger_600"],
        linestyle="--",
        linewidth=1.2,
        label="SDG 12 Gate (55/100)",
    )
    ax.axhline(
        MAX_GREEN_DISCOUNT_BPS,
        color=VERIGREEN_PALETTE["amber_500"],
        linestyle=":",
        linewidth=1.4,
        label=f"Max Discount Cap ({MAX_GREEN_DISCOUNT_BPS} bps)",
    )
    sample_pts = [(int(r["green_score"]), int(r["discount_bps"])) for r in ctx.portfolio_rows] or [
        (68, 130),
        (75, 200),
        (84, 290),
    ]
    pt_x = [p[0] for p in sample_pts] + [100]
    pt_y = [p[1] for p in sample_pts] + [MAX_GREEN_DISCOUNT_BPS]
    ax.scatter(pt_x, pt_y, color=VERIGREEN_PALETTE["forest_950"], zorder=5)
    for sc, bps in sample_pts[:3]:
        ax.annotate(
            f"{bps} bps\n({18.0 - bps / 100:.2f}% APR)",
            (sc, bps),
            textcoords="offset points",
            xytext=(-18, 12),
            fontsize=8,
        )
    ax.set_xlabel("Verified SDG 12 Resource Efficiency Score (/100)")
    ax.set_ylabel("Z3 Rate Discount (bps)")
    ax.set_ylim(-20, 520)
    ax.set_title(
        "Deterministic Z3 Linear Covenant Pricing Schedule",
        fontsize=11.5,
        fontweight="bold",
        pad=10,
    )
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    return _save_fig(fig, out_path)


def _render_slide09_evals(ctx: ReportContext, out_path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    metrics = [
        (
            "Onto. Control\n(Raw DDL)",
            ctx.ontology_control_exact * 100.0,
            VERIGREEN_PALETTE["danger_600"],
        ),
        (
            "Onto. Treat.\n(Certified)",
            ctx.ontology_treatment_exact * 100.0,
            VERIGREEN_PALETTE["forest_900"],
        ),
        ("Refusal\nControl", ctx.ontology_control_refusal * 100.0, VERIGREEN_PALETTE["slate_500"]),
        (
            "Refusal\nTreatment",
            ctx.ontology_treatment_refusal * 100.0,
            VERIGREEN_PALETTE["emerald_700"],
        ),
        (
            "Gold-30\nExact",
            ctx.gold_eval_row_averages.get("verdict_exact_match", 0.0) * 100.0,
            VERIGREEN_PALETTE["emerald_500"],
        ),
        (
            "Adversarial\nF1",
            ctx.gold_eval_summary_metrics.get("adversarial_f1", 0.0) * 100.0,
            VERIGREEN_PALETTE["amber_500"],
        ),
    ]
    labels = [m[0] for m in metrics]
    vals = [m[1] for m in metrics]
    cols = [m[2] for m in metrics]
    bars = ax.bar(labels, vals, color=cols, width=0.58)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Score (%)")
    ax.set_title(
        "Semantic Governance & Gold-30 Safety Benchmarks", fontsize=11.5, fontweight="bold", pad=10
    )
    ax.tick_params(axis="x", labelsize=8)
    for bar, val in zip(bars, vals, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + 2.5,
            f"{val:.1f}%",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )
    return _save_fig(fig, out_path)


def _render_slide10_portfolio(ctx: ReportContext, out_path: Path) -> Path:
    fig, (ax_l, ax_r) = plt.subplots(2, 1, figsize=(6.2, 4.3), sharex=True)
    rows = list(ctx.portfolio_rows) or [
        {"case_id": "NONE", "monthly_savings_usd": 0.0, "monthly_co2_kg": 0.0}
    ]
    labels = [str(r.get("case_id", "")).replace("MSME-", "") for r in rows]
    savings = [float(r.get("monthly_savings_usd", 0.0)) for r in rows]
    co2 = [float(r.get("monthly_co2_kg", 0.0)) for r in rows]

    b1 = ax_l.bar(labels, savings, color=VERIGREEN_PALETTE["emerald_700"], width=0.5)
    ax_l.set_ylabel("Savings (USD/mo)")
    ax_l.set_title("Modelled $36K MSME Portfolio Economics", fontsize=11.5, fontweight="bold")
    max_s = max(savings + [1.0])
    ax_l.set_ylim(0, max_s * 1.25)
    for bar, val in zip(b1, savings, strict=True):
        ax_l.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + max_s * 0.03,
            f"${val:.2f}",
            ha="center",
            fontsize=8.5,
        )

    b2 = ax_r.bar(labels, co2, color=VERIGREEN_PALETTE["forest_900"], width=0.5)
    ax_r.set_ylabel("Avoided (kgCO2e/mo)")
    ax_r.tick_params(axis="x", labelsize=8.5)
    max_c = max(co2 + [1.0])
    ax_r.set_ylim(0, max_c * 1.25)
    for bar, val in zip(b2, co2, strict=True):
        ax_r.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + max_c * 0.03,
            f"{val:.1f}",
            ha="center",
            fontsize=8.5,
        )

    fig.tight_layout(h_pad=1.2)
    return _save_fig(fig, out_path)


def render_all_pngs(ctx: ReportContext, out_dir: Path) -> dict[str, Path]:
    """Render high-DPI Matplotlib PNG charts synced strictly to VERIGREEN_PALETTE."""
    _apply_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "mece_quarantine_png": _render_slide04_mece(
            ctx, out_path=out_dir / "slide04_mece_quarantine.png"
        ),
        "quadrant_map_png": _render_slide05_quadrants(
            ctx, out_path=out_dir / "slide05_quadrants_comparison.png"
        ),
        "africa_alpha_png": _render_slide06_africa_top10(
            ctx, out_path=out_dir / "slide06_africa_alpha_top10.png"
        ),
        "ml_shap_png": _render_slide07_ml_shap(
            ctx, out_path=out_dir / "slide07_ml_ablation_shap.png"
        ),
        "z3_discount_png": _render_slide08_z3_curve(
            ctx, out_path=out_dir / "slide08_z3_covenant_curve.png"
        ),
        "ontology_gold_png": _render_slide09_evals(
            ctx, out_path=out_dir / "slide09_ontology_and_gold_eval.png"
        ),
        "unit_econ_png": _render_slide10_portfolio(
            ctx, out_path=out_dir / "slide10_portfolio_unit_economics.png"
        ),
    }
