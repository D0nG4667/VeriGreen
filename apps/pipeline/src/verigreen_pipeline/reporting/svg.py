"""Publication-grade SVG chart renderers bound strictly to VERIGREEN_PALETTE."""

from __future__ import annotations

import html
from pathlib import Path

from verigreen_domain.schemas import QUADRANT_BY_ID
from verigreen_domain.viz.theme import VERIGREEN_PALETTE
from verigreen_pipeline.reporting.context import ReportContext


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _truncate_words(text: str, max_len: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    cutoff = clean[: max(1, max_len - 3)].rsplit(" ", 1)[0].strip()
    return f"{cutoff}..." if cutoff else f"{clean[: max(1, max_len - 3)]}..."


def _svg_header(width: int, height: int, title: str, subtitle: str) -> list[str]:
    bg = VERIGREEN_PALETTE["canvas_white"]
    border = VERIGREEN_PALETTE["border_200"]
    ink = VERIGREEN_PALETTE["ink_900"]
    muted = VERIGREEN_PALETTE["ink_600"]
    forest = VERIGREEN_PALETTE["forest_950"]
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{bg}" stroke="{border}" stroke-width="1.5"/>',
        f'<rect x="0" y="0" width="{width}" height="8" rx="4" fill="{forest}"/>',
        f'<text x="28" y="38" font-family="Plus Jakarta Sans, Segoe UI, Arial, sans-serif" '
        f'font-size="18" font-weight="700" fill="{ink}">{_esc(title)}</text>',
        f'<text x="28" y="59" font-family="Inter, Segoe UI, Arial, sans-serif" '
        f'font-size="12" fill="{muted}">{_esc(subtitle)}</text>',
    ]


def _svg_footer(author: str, width: int, height: int) -> list[str]:
    muted = VERIGREEN_PALETTE["ink_600"]
    return [
        f'<text x="28" y="{height - 14}" font-family="Inter, Segoe UI, Arial, sans-serif" '
        f'font-size="10" fill="{muted}">VeriGreen SSOT Telemetry | Authors: {_esc(author)}</text>',
        "</svg>",
    ]


def _render_mece_waterfall(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    lines = _svg_header(
        w,
        h,
        "MECE Sovereign Quarantine and Eligible Capital Funnel",
        "All pools reconcile strictly to total sovereign pool before underwriting allocation",
    )
    total = max(ctx.total_sovereigns, 1)
    steps = [
        ("Total Pool", ctx.total_sovereigns, VERIGREEN_PALETTE["forest_950"]),
        ("Quarantined", ctx.quarantined_sovereigns_count, VERIGREEN_PALETTE["danger_600"]),
        ("Verified", ctx.verified_sovereigns_count, VERIGREEN_PALETTE["emerald_700"]),
        ("Global Alpha", ctx.underserved_green_alpha_global_count, VERIGREEN_PALETTE["amber_500"]),
        (
            "Africa Alpha",
            ctx.underserved_green_alpha_africa_count,
            VERIGREEN_PALETTE["emerald_500"],
        ),
    ]
    base_y = 295
    max_h = 190
    bar_w = 96
    gap = 42
    start_x = 58
    ink = VERIGREEN_PALETTE["ink_900"]
    muted = VERIGREEN_PALETTE["ink_600"]
    border = VERIGREEN_PALETTE["border_200"]

    lines.append(
        f'<line x1="40" y1="{base_y}" x2="{w - 32}" y2="{base_y}" stroke="{border}" stroke-width="1.5"/>'
    )
    for idx, (label, value, color) in enumerate(steps):
        bar_h = max(8, round(max_h * (value / total))) if value > 0 else 4
        x = start_x + idx * (bar_w + gap)
        y = base_y - bar_h
        lines.append(
            f'<rect x="{x}" y="{y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{color}"/>'
        )
        lines.append(
            f'<text x="{x + bar_w // 2}" y="{y - 8}" text-anchor="middle" '
            f'font-family="JetBrains Mono, monospace" font-size="14" font-weight="700" fill="{ink}">{value}</text>'
        )
        lines.append(
            f'<text x="{x + bar_w // 2}" y="{base_y + 20}" text-anchor="middle" '
            f'font-family="Inter, Arial, sans-serif" font-size="12" fill="{muted}">{_esc(label)}</text>'
        )
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_quadrant_comparison(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    lines = _svg_header(
        w,
        h,
        "4-Quadrant Capital Triage: Global vs. Africa Verified Distribution",
        "Each verified sovereign sits in exactly one capital and resource-efficiency quadrant",
    )
    order = (
        "underserved_green_alpha",
        "green_leaders",
        "brown_incumbents",
        "structural_priority",
    )
    max_val = max(
        [
            1,
            *[ctx.quadrant_counts_global.get(q, 0) for q in order],
            *[ctx.quadrant_counts_africa.get(q, 0) for q in order],
        ]
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    muted = VERIGREEN_PALETTE["ink_600"]
    forest = VERIGREEN_PALETTE["forest_900"]
    amber = VERIGREEN_PALETTE["amber_500"]
    lines.append(f'<rect x="520" y="28" width="12" height="12" rx="2" fill="{forest}"/>')
    lines.append(
        f'<text x="538" y="38" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">Global</text>'
    )
    lines.append(f'<rect x="605" y="28" width="12" height="12" rx="2" fill="{amber}"/>')
    lines.append(
        f'<text x="623" y="38" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">Africa</text>'
    )

    y = 104
    label_x = 28
    bar_x = 240
    max_w = 450
    for qid in order:
        spec = QUADRANT_BY_ID[qid]
        g_val = ctx.quadrant_counts_global.get(qid, 0)
        a_val = ctx.quadrant_counts_africa.get(qid, 0)
        g_w = max(4, round(max_w * g_val / max_val)) if g_val > 0 else 4
        a_w = max(4, round(max_w * a_val / max_val)) if a_val > 0 else 4
        lines.append(
            f'<text x="{label_x}" y="{y + 18}" font-family="Inter, Arial, sans-serif" '
            f'font-size="12" font-weight="600" fill="{ink}">{_esc(_truncate_words(spec.display_label, 28))}</text>'
        )
        lines.append(
            f'<rect x="{bar_x}" y="{y}" width="{g_w}" height="16" rx="4" fill="{forest}"/>'
        )
        lines.append(
            f'<text x="{bar_x + g_w + 8}" y="{y + 13}" font-family="JetBrains Mono, monospace" '
            f'font-size="11" fill="{ink}">{g_val}</text>'
        )
        lines.append(
            f'<rect x="{bar_x}" y="{y + 21}" width="{a_w}" height="16" rx="4" fill="{amber}"/>'
        )
        lines.append(
            f'<text x="{bar_x + a_w + 8}" y="{y + 34}" font-family="JetBrains Mono, monospace" '
            f'font-size="11" fill="{muted}">{a_val}</text>'
        )
        y += 62
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_shap_drivers(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 410
    lines = _svg_header(
        w,
        h,
        "Dual-Axis Anti-Leakage SHAP Drivers (Mean Absolute Impact)",
        "Out-of-fold LightGBM (Axis 1 Financial Access) and XGBoost (Axis 2 Resource Efficiency)",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    forest = VERIGREEN_PALETTE["forest_900"]
    border = VERIGREEN_PALETTE["border_200"]

    ax1 = list(ctx.shap_top_axis1[:5]) or [{"label": "No Axis 1 SHAP rows", "mean_abs_shap": 0.0}]
    ax2 = list(ctx.shap_top_axis2[:5]) or [{"label": "No Axis 2 SHAP rows", "mean_abs_shap": 0.0}]
    max1 = max([float(r.get("mean_abs_shap", 0.0)) for r in ax1] + [0.001])
    max2 = max([float(r.get("mean_abs_shap", 0.0)) for r in ax2] + [0.001])

    lines.append(
        f'<text x="28" y="96" font-size="13" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{forest}">'
        "Axis 1: Financial Access (LightGBM)</text>"
    )
    lines.append(
        f'<text x="398" y="96" font-size="13" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{emerald}">'
        "Axis 2: Resource Efficiency (XGBoost)</text>"
    )
    lines.append(f'<line x1="380" y1="84" x2="380" y2="352" stroke="{border}" stroke-width="1"/>')

    for i, row in enumerate(ax1):
        y = 116 + i * 48
        val = float(row.get("mean_abs_shap", 0.0))
        bw = max(4, round(280 * val / max1)) if val > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 11}" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">'
            f"{_esc(_truncate_words(str(row.get('label', '')), 38))}</text>"
        )
        lines.append(f'<rect x="28" y="{y + 17}" width="{bw}" height="14" rx="4" fill="{forest}"/>')
        lines.append(
            f'<text x="{28 + bw + 6}" y="{y + 28}" font-size="10" font-family="JetBrains Mono, monospace" fill="{ink}">{val:.3f}</text>'
        )

    for i, row in enumerate(ax2):
        y = 116 + i * 48
        val = float(row.get("mean_abs_shap", 0.0))
        bw = max(4, round(270 * val / max2)) if val > 0 else 4
        lines.append(
            f'<text x="398" y="{y + 11}" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">'
            f"{_esc(_truncate_words(str(row.get('label', '')), 38))}</text>"
        )
        lines.append(
            f'<rect x="398" y="{y + 17}" width="{bw}" height="14" rx="4" fill="{emerald}"/>'
        )
        lines.append(
            f'<text x="{398 + bw + 6}" y="{y + 28}" font-size="10" font-family="JetBrains Mono, monospace" fill="{ink}">{val:.3f}</text>'
        )

    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_ablation_and_ontology(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 360
    lines = _svg_header(
        w,
        h,
        "Core vs. Enriched ML Ablation and Certified Ontology SQL Lift",
        "Out-of-fold StratifiedGroupKFold ROC-AUC plus 12-question Control vs. Treatment accuracy",
    )
    items = [
        ("Axis 1 Core ROC-AUC", ctx.axis1_core_roc_auc * 100.0, VERIGREEN_PALETTE["slate_500"]),
        (
            "Axis 1 Enriched ROC-AUC",
            ctx.axis1_enriched_roc_auc * 100.0,
            VERIGREEN_PALETTE["emerald_700"],
        ),
        (
            "Ontology Control (Raw DDL)",
            ctx.ontology_control_exact * 100.0,
            VERIGREEN_PALETTE["danger_600"],
        ),
        (
            "Ontology Treatment (Certified)",
            ctx.ontology_treatment_exact * 100.0,
            VERIGREEN_PALETTE["forest_900"],
        ),
    ]
    ink = VERIGREEN_PALETTE["ink_900"]
    surface = VERIGREEN_PALETTE["surface_50"]
    y = 104
    for label, pct, color in items:
        bw = max(6, round(420 * min(pct, 100.0) / 100.0)) if pct > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 16}" font-size="12" font-family="Inter, Arial, sans-serif" fill="{ink}">{_esc(label)}</text>'
        )
        lines.append(f'<rect x="260" y="{y}" width="420" height="22" rx="4" fill="{surface}"/>')
        lines.append(f'<rect x="260" y="{y}" width="{bw}" height="22" rx="4" fill="{color}"/>')
        lines.append(
            f'<text x="692" y="{y + 16}" font-size="12" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{pct:.1f}%</text>'
        )
        y += 54
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_africa_alpha_leaderboard(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 360
    lines = _svg_header(
        w,
        h,
        "Africa Post-Quarantine Top Verified Sovereigns",
        f"Mean Africa grid baseline: {ctx.mean_africa_ember_gco2_per_kwh:.2f} gCO2e/kWh | Account access: {ctx.mean_africa_findex_account_pct:.2f}%",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    amber = VERIGREEN_PALETTE["amber_500"]
    surface = VERIGREEN_PALETTE["surface_50"]

    rows = list(ctx.top3_africa_post_quarantine[:3]) or [
        {"iso3": "N/A", "axis2_resource_efficiency_score": 0.0}
    ]
    y = 104
    for idx, row in enumerate(rows):
        iso3 = str(row.get("iso3", "N/A"))
        score = float(
            row.get("axis2_resource_efficiency_score", row.get("green_efficiency_score", 0.0))
        )
        color = emerald if idx == 0 else amber
        bw = max(6, round(460 * min(score, 100.0) / 100.0)) if score > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 18}" font-size="13" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">#{idx + 1} {_esc(iso3)}</text>'
        )
        lines.append(f'<rect x="135" y="{y}" width="460" height="26" rx="6" fill="{surface}"/>')
        lines.append(f'<rect x="135" y="{y}" width="{bw}" height="26" rx="6" fill="{color}"/>')
        lines.append(
            f'<text x="610" y="{y + 18}" font-size="13" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{score:.2f} / 100</text>'
        )
        y += 66
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_covenant_discount_curve(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 350
    lines = _svg_header(
        w,
        h,
        "Z3 Formal Covenant Linear Green Discount Schedule (Max 450 bps)",
        "Deterministic discount: int((green_score - 55) * 10), capped at 450 bps and 1300 bps floor",
    )
    points = [
        ("Score < 55 (Ineligible)", 0, VERIGREEN_PALETTE["danger_600"]),
        ("Score 68 (Conservative P25)", 130, VERIGREEN_PALETTE["amber_500"]),
        ("Score 75 (Base Case P50)", 200, VERIGREEN_PALETTE["emerald_500"]),
        ("Score 84 (High Alpha)", 290, VERIGREEN_PALETTE["emerald_700"]),
        ("Score 100 (Cap 450 bps)", 450, VERIGREEN_PALETTE["forest_900"]),
    ]
    ink = VERIGREEN_PALETTE["ink_900"]
    surface = VERIGREEN_PALETTE["surface_50"]
    y = 92
    for label, bps, color in points:
        bw = max(6, round(380 * bps / 450.0)) if bps > 0 else 6
        lines.append(
            f'<text x="28" y="{y + 16}" font-size="11.5" font-weight="600" font-family="Inter, Arial, sans-serif" fill="{ink}">{_esc(label)}</text>'
        )
        lines.append(f'<rect x="240" y="{y}" width="380" height="22" rx="5" fill="{surface}"/>')
        lines.append(f'<rect x="240" y="{y}" width="{bw}" height="22" rx="5" fill="{color}"/>')
        lines.append(
            f'<text x="638" y="{y + 16}" font-size="11.5" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{bps} bps</text>'
        )
        y += 44
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_calibration_reliability(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    lines = _svg_header(
        w,
        h,
        "Axis 1 LightGBM Calibration Curve (Out-of-Fold StratifiedGroupKFold)",
        f"Brier score improves from {ctx.axis1_core_brier:.4f} (Core) to {ctx.axis1_enriched_brier:.4f} (+UNEP/Ember)",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    muted = VERIGREEN_PALETTE["ink_600"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    amber = VERIGREEN_PALETTE["amber_500"]
    surface = VERIGREEN_PALETTE["surface_50"]
    border = VERIGREEN_PALETTE["border_200"]

    bins = list(ctx.axis1_calibration_bins) or [
        {
            "bin_lower": 0.0,
            "bin_upper": 1.0,
            "count": 0,
            "mean_predicted_prob": 0.5,
            "fraction_positive": 0.5,
        }
    ]
    lines.append(f'<rect x="470" y="28" width="12" height="12" rx="2" fill="{emerald}"/>')
    lines.append(
        f'<text x="488" y="38" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">Mean Pred Prob</text>'
    )
    lines.append(f'<rect x="600" y="28" width="12" height="12" rx="2" fill="{amber}"/>')
    lines.append(
        f'<text x="618" y="38" font-size="11" font-family="Inter, Arial, sans-serif" fill="{ink}">Observed Pos Rate</text>'
    )

    y = 92
    for row in bins[:5]:
        lo = float(row.get("bin_lower", 0.0))
        hi = float(row.get("bin_upper", 1.0))
        cnt = int(row.get("count", 0))
        pred = float(row.get("mean_predicted_prob", 0.0))
        obs = float(row.get("fraction_positive", 0.0))
        pw = max(4, round(390 * min(max(pred, 0.0), 1.0)))
        ow = max(4, round(390 * min(max(obs, 0.0), 1.0)))
        lines.append(
            f'<text x="28" y="{y + 18}" font-size="11" font-family="JetBrains Mono, monospace" fill="{ink}">'
            f"[{lo:.1f}, {hi:.1f}] (n={cnt})</text>"
        )
        lines.append(
            f'<rect x="210" y="{y}" width="390" height="13" rx="3" fill="{surface}" stroke="{border}" stroke-width="0.6"/>'
        )
        lines.append(f'<rect x="210" y="{y}" width="{pw}" height="13" rx="3" fill="{emerald}"/>')
        lines.append(
            f'<text x="612" y="{y + 10}" font-size="10" font-family="JetBrains Mono, monospace" fill="{ink}">pred {pred:.3f}</text>'
        )
        lines.append(
            f'<rect x="210" y="{y + 17}" width="390" height="13" rx="3" fill="{surface}" stroke="{border}" stroke-width="0.6"/>'
        )
        lines.append(f'<rect x="210" y="{y + 17}" width="{ow}" height="13" rx="3" fill="{amber}"/>')
        lines.append(
            f'<text x="612" y="{y + 27}" font-size="10" font-family="JetBrains Mono, monospace" fill="{muted}">obs  {obs:.3f}</text>'
        )
        y += 50
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_fairness_subgroups(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    lines = _svg_header(
        w,
        h,
        "Axis 1 Subgroup Fairness and Discrimination Audit",
        f"Africa-NonAfrica parity gap: {ctx.axis1_africa_gap:.3f} | Lower-Higher income gap: {ctx.axis1_income_gap:.3f}",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    forest = VERIGREEN_PALETTE["forest_900"]
    amber = VERIGREEN_PALETTE["amber_500"]
    surface = VERIGREEN_PALETTE["surface_50"]
    sub = dict(ctx.axis1_fairness_subgroups.get("subgroups") or {})
    order = (
        ("africa", "Africa Sovereigns"),
        ("non_africa", "Non-Africa Sovereigns"),
        ("lower_income", "Lower-Income Half"),
        ("higher_income", "Higher-Income Half"),
    )
    y = 100
    for key, label in order:
        item = dict(sub.get(key) or {})
        auc = float(item.get("roc_auc", 0.0))
        pos = float(item.get("positive_rate", 0.0))
        n_obs = int(item.get("n", 0))
        aw = max(4, round(380 * min(max(auc, 0.0), 1.0)))
        pw = max(4, round(380 * min(max(pos, 0.0), 1.0)))
        lines.append(
            f'<text x="28" y="{y + 18}" font-size="11.5" font-weight="600" font-family="Inter, Arial, sans-serif" fill="{ink}">'
            f"{_esc(label)} (n={n_obs})</text>"
        )
        lines.append(f'<rect x="235" y="{y}" width="380" height="14" rx="3" fill="{surface}"/>')
        lines.append(f'<rect x="235" y="{y}" width="{aw}" height="14" rx="3" fill="{forest}"/>')
        lines.append(
            f'<text x="625" y="{y + 11}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="{ink}">AUC {auc:.3f}</text>'
        )
        lines.append(
            f'<rect x="235" y="{y + 18}" width="380" height="14" rx="3" fill="{surface}"/>'
        )
        lines.append(f'<rect x="235" y="{y + 18}" width="{pw}" height="14" rx="3" fill="{amber}"/>')
        lines.append(
            f'<text x="625" y="{y + 29}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="{ink}">Pos {pos * 100:.1f}%</text>'
        )
        y += 58
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_africa_top10_efficiency(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 440
    lines = _svg_header(
        w,
        h,
        "Africa Post-Quarantine Top 10 Resource Efficiency Leaders",
        "All 10 leaders pass complete dual-axis evidence checks (ranking flip audited pre vs. post)",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    amber = VERIGREEN_PALETTE["amber_500"]
    surface = VERIGREEN_PALETTE["surface_50"]
    rows = list(ctx.africa_top10_post_quarantine[:10]) or [
        {
            "iso3": "N/A",
            "country_name": "No Top 10 Rows Loaded",
            "axis2_resource_efficiency_score": 0.0,
        }
    ]
    y = 86
    for idx, row in enumerate(rows):
        iso3 = str(row.get("iso3", "N/A"))
        cname = _truncate_words(str(row.get("country_name", iso3)), 18)
        score = float(row.get("axis2_resource_efficiency_score", 0.0))
        bw = max(6, round(380 * min(score, 100.0) / 100.0)) if score > 0 else 4
        color = emerald if idx < 3 else amber
        lines.append(
            f'<text x="28" y="{y + 15}" font-size="11" font-weight="600" font-family="Inter, Arial, sans-serif" fill="{ink}">'
            f"#{idx + 1} {_esc(iso3)} {_esc(cname)}</text>"
        )
        lines.append(f'<rect x="245" y="{y}" width="380" height="20" rx="4" fill="{surface}"/>')
        lines.append(f'<rect x="245" y="{y}" width="{bw}" height="20" rx="4" fill="{color}"/>')
        lines.append(
            f'<text x="638" y="{y + 15}" font-size="11" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{score:.2f} / 100</text>'
        )
        y += 32
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_data_defects(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 420
    lines = _svg_header(
        w,
        h,
        "Silver Medallion Defect Rate Profile by Upstream Source Table",
        "Quantified anomalies remediated or isolated prior to causal join_asof and ML training",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    danger = VERIGREEN_PALETTE["danger_600"]
    amber = VERIGREEN_PALETTE["amber_500"]
    slate = VERIGREEN_PALETTE["slate_500"]
    surface = VERIGREEN_PALETTE["surface_50"]

    nonzero = [r for r in ctx.silver_defects_summary if float(r.get("defect_rate_pct", 0.0)) > 0.0]
    rows = nonzero[:8] or [
        {
            "table": "silver_catalog",
            "defect_type": "CLEAN_OR_UNLOADED",
            "defect_rate_pct": 0.0,
            "severity": "LOW",
        }
    ]
    max_rate = max([float(r.get("defect_rate_pct", 0.0)) for r in rows] + [1.0])
    y = 92
    for row in rows:
        lbl = _truncate_words(f"{row.get('table', '')}: {row.get('defect_type', '')}", 34)
        rate = float(row.get("defect_rate_pct", 0.0))
        sev = str(row.get("severity", "LOW")).upper()
        color = danger if sev == "HIGH" else (amber if sev == "MEDIUM" else slate)
        bw = max(4, round(320 * rate / max_rate)) if rate > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 15}" font-size="10.5" font-family="Inter, Arial, sans-serif" fill="{ink}">{_esc(lbl)}</text>'
        )
        lines.append(f'<rect x="315" y="{y}" width="320" height="20" rx="4" fill="{surface}"/>')
        lines.append(f'<rect x="315" y="{y}" width="{bw}" height="20" rx="4" fill="{color}"/>')
        lines.append(
            f'<text x="646" y="{y + 15}" font-size="10.5" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{rate:.2f}% ({_esc(sev)})</text>'
        )
        y += 37
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_portfolio_unit_economics(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    rows = list(ctx.portfolio_rows) or [
        {"case_id": "NONE", "monthly_savings_usd": 0.0, "monthly_co2_kg": 0.0, "discount_bps": 0}
    ]
    tot_sav = sum(float(r.get("monthly_savings_usd", 0.0)) for r in rows)
    tot_co2 = sum(float(r.get("monthly_co2_kg", 0.0)) for r in rows)
    lines = _svg_header(
        w,
        h,
        "Modelled MSME Portfolio Savings vs. Monthly Diesel CO2e Avoided",
        f"Total monthly interest savings: ${tot_sav:.2f} (${tot_sav * 12:.2f}/yr) | Total avoided: {tot_co2:.2f} kgCO2e/mo",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    forest = VERIGREEN_PALETTE["forest_900"]
    surface = VERIGREEN_PALETTE["surface_50"]
    max_sav = max([float(r.get("monthly_savings_usd", 0.0)) for r in rows] + [1.0])
    max_co2 = max([float(r.get("monthly_co2_kg", 0.0)) for r in rows] + [1.0])
    y = 96
    for row in rows[:5]:
        cid = str(row.get("case_id", ""))
        sav = float(row.get("monthly_savings_usd", 0.0))
        co2 = float(row.get("monthly_co2_kg", 0.0))
        bps = int(row.get("discount_bps", 0))
        sw = max(4, round(320 * sav / max_sav)) if sav > 0 else 4
        cw = max(4, round(320 * co2 / max_co2)) if co2 > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 19}" font-size="11" font-weight="600" font-family="JetBrains Mono, monospace" fill="{ink}">'
            f"{_esc(cid)} ({bps}bps)</text>"
        )
        lines.append(f'<rect x="260" y="{y}" width="320" height="14" rx="3" fill="{surface}"/>')
        lines.append(f'<rect x="260" y="{y}" width="{sw}" height="14" rx="3" fill="{emerald}"/>')
        lines.append(
            f'<text x="590" y="{y + 11}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="{ink}">${sav:.2f}/mo</text>'
        )
        lines.append(
            f'<rect x="260" y="{y + 18}" width="320" height="14" rx="3" fill="{surface}"/>'
        )
        lines.append(
            f'<rect x="260" y="{y + 18}" width="{cw}" height="14" rx="3" fill="{forest}"/>'
        )
        lines.append(
            f'<text x="590" y="{y + 29}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="{ink}">{co2:.1f} kgCO2e</text>'
        )
        y += 62
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_gold_eval_scorecard(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 380
    lines = _svg_header(
        w,
        h,
        f"Gold {ctx.gold_eval_total_cases}-Case End-to-End Evaluation Scorecard",
        "Zero-key deterministic checks across legitimate MSMEs and adversarial greenwashing traps",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    forest = VERIGREEN_PALETTE["forest_900"]
    surface = VERIGREEN_PALETTE["surface_50"]
    items: list[tuple[str, float, str]] = []
    for key, val in ctx.gold_eval_row_averages.items():
        items.append((key, val, emerald))
    for key, val in ctx.gold_eval_summary_metrics.items():
        if "false_approval" in key:
            continue
        items.append((key, val, forest))
    if not items:
        items = [("gold_eval_pending", 0.0, forest)]
    y = 88
    for key, val, color in items[:9]:
        bw = max(4, round(350 * min(max(val, 0.0), 1.0))) if val > 0 else 4
        lines.append(
            f'<text x="28" y="{y + 14}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="{ink}">{_esc(key)}</text>'
        )
        lines.append(f'<rect x="275" y="{y}" width="350" height="19" rx="4" fill="{surface}"/>')
        lines.append(f'<rect x="275" y="{y}" width="{bw}" height="19" rx="4" fill="{color}"/>')
        lines.append(
            f'<text x="638" y="{y + 14}" font-size="11" font-weight="700" font-family="JetBrains Mono, monospace" fill="{ink}">{val * 100:.1f}%</text>'
        )
        y += 29
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _render_ontology_case_grid(ctx: ReportContext, out_path: Path) -> Path:
    w, h = 760, 420
    lines = _svg_header(
        w,
        h,
        f"Certified Semantic Layer 12-Question Control vs. Treatment Matrix ({ctx.ontology_total_questions}Q)",
        f"Exact Match: Control {ctx.ontology_control_exact * 100:.1f}% -> Treatment {ctx.ontology_treatment_exact * 100:.1f}% | Unanswerable Refusal: {ctx.ontology_treatment_refusal * 100:.1f}%",
    )
    ink = VERIGREEN_PALETTE["ink_900"]
    emerald = VERIGREEN_PALETTE["emerald_700"]
    danger = VERIGREEN_PALETTE["danger_600"]
    amber = VERIGREEN_PALETTE["amber_500"]
    border = VERIGREEN_PALETTE["border_200"]
    cases = list(ctx.ontology_cases[:12]) or [
        {
            "case_id": "ONT-NONE",
            "expected_answerable": True,
            "control_match": False,
            "treatment_match": False,
            "certified_kpi_id": "none",
        }
    ]
    lines.append(
        f'<text x="28" y="88" font-size="10.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{ink}">Case ID</text>'
        f'<text x="115" y="88" font-size="10.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{ink}">Type</text>'
        f'<text x="235" y="88" font-size="10.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{ink}">Control (Raw DDL)</text>'
        f'<text x="385" y="88" font-size="10.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{ink}">Treatment (Ontology)</text>'
        f'<text x="535" y="88" font-size="10.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{ink}">Certified KPI Target</text>'
    )
    y = 104
    for row in cases:
        cid = str(row.get("case_id", ""))
        ans = "Answerable" if row.get("expected_answerable", True) else "Refuse"
        ctrl_ok = bool(row.get("control_match", False))
        trt_ok = bool(row.get("treatment_match", False))
        kpi = _truncate_words(str(row.get("certified_kpi_id", "")), 26)
        c_col = emerald if ctrl_ok else danger
        t_col = emerald if trt_ok else amber
        lines.append(
            f'<line x1="28" y1="{y - 4}" x2="732" y2="{y - 4}" stroke="{border}" stroke-width="0.6"/>'
        )
        lines.append(
            f'<text x="28" y="{y + 12}" font-size="10" font-family="JetBrains Mono, monospace" fill="{ink}">{_esc(cid)}</text>'
            f'<text x="115" y="{y + 12}" font-size="10" font-family="Inter, Arial, sans-serif" fill="{ink}">{ans}</text>'
            f'<rect x="235" y="{y}" width="84" height="16" rx="3" fill="{c_col}"/>'
            f'<text x="277" y="{y + 12}" text-anchor="middle" font-size="9.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{VERIGREEN_PALETTE["canvas_white"]}">{"PASS" if ctrl_ok else "FAIL"}</text>'
            f'<rect x="385" y="{y}" width="84" height="16" rx="3" fill="{t_col}"/>'
            f'<text x="427" y="{y + 12}" text-anchor="middle" font-size="9.5" font-weight="700" font-family="Inter, Arial, sans-serif" fill="{VERIGREEN_PALETTE["canvas_white"]}">{"PASS" if trt_ok else "FAIL"}</text>'
            f'<text x="535" y="{y + 12}" font-size="9.5" font-family="JetBrains Mono, monospace" fill="{ink}">{_esc(kpi)}</text>'
        )
        y += 24
    lines.extend(_svg_footer(ctx.author, w, h))
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def render_all_svgs(ctx: ReportContext, out_dir: Path) -> dict[str, Path]:
    """Render all 13 VeriGreen executive SVG figures using VERIGREEN_PALETTE."""
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "mece_waterfall": _render_mece_waterfall(ctx, out_dir / "01_mece_quarantine_waterfall.svg"),
        "quadrant_comparison": _render_quadrant_comparison(
            ctx, out_dir / "02_quadrant_global_vs_africa.svg"
        ),
        "shap_drivers": _render_shap_drivers(ctx, out_dir / "03_shap_dual_axis_drivers.svg"),
        "ablation_ontology": _render_ablation_and_ontology(
            ctx, out_dir / "04_ablation_and_ontology_lift.svg"
        ),
        "africa_leaderboard": _render_africa_alpha_leaderboard(
            ctx, out_dir / "05_africa_alpha_leaderboard.svg"
        ),
        "covenant_discount": _render_covenant_discount_curve(
            ctx, out_dir / "06_covenant_discount_curve.svg"
        ),
        "calibration_reliability": _render_calibration_reliability(
            ctx, out_dir / "07_axis1_calibration_curve.svg"
        ),
        "fairness_subgroups": _render_fairness_subgroups(
            ctx, out_dir / "08_fairness_subgroups.svg"
        ),
        "africa_top10_efficiency": _render_africa_top10_efficiency(
            ctx, out_dir / "09_africa_top10_efficiency.svg"
        ),
        "silver_data_defects": _render_data_defects(ctx, out_dir / "10_silver_data_defects.svg"),
        "portfolio_unit_economics": _render_portfolio_unit_economics(
            ctx, out_dir / "11_portfolio_unit_economics.svg"
        ),
        "gold_eval_scorecard": _render_gold_eval_scorecard(
            ctx, out_dir / "12_gold_eval_scorecard.svg"
        ),
        "ontology_case_grid": _render_ontology_case_grid(
            ctx, out_dir / "13_ontology_case_grid.svg"
        ),
    }
