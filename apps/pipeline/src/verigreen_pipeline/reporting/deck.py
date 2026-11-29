"""Modular 12-slide PowerPoint pitch deck compiler strictly using VERIGREEN_PALETTE."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from verigreen_domain.schemas import COVENANT_RULES, QUADRANTS
from verigreen_domain.viz.theme import hex_to_rgb
from verigreen_pipeline.reporting.context import ReportContext, build_roadmap_phases
from verigreen_pipeline.reporting.workbook import sanitize_ooxml_author


def _rgb(token: str) -> RGBColor:
    r, g, b = hex_to_rgb(token)
    return RGBColor(r, g, b)


def _add_banner(slide: object, title: str, subtitle: str, slide_num: int, author: str) -> None:
    s = slide  # type: ignore[assignment]
    header_bar = s.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.1)
    )
    header_bar.fill.solid()
    header_bar.fill.fore_color.rgb = _rgb("forest_950")
    header_bar.line.fill.background()

    accent_bar = s.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.1), Inches(13.333), Inches(0.06)
    )
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = _rgb("emerald_500")
    accent_bar.line.fill.background()

    tb = s.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(11.8), Inches(0.9))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(24)
    p1.font.bold = True
    p1.font.color.rgb = _rgb("canvas_white")

    p2 = tf.add_paragraph()
    p2.text = subtitle
    p2.font.size = Pt(12)
    p2.font.color.rgb = _rgb("amber_100")

    footer = s.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12.2), Inches(0.32))
    fp = footer.text_frame.paragraphs[0]
    fp.text = (
        f"VeriGreen | 10Alytics Global Hackathon 2026 | Authors: {author} | Slide {slide_num}/12"
    )
    fp.font.size = Pt(10)
    fp.font.color.rgb = _rgb("ink_600")


def _add_card(
    slide: object,
    left: float,
    top: float,
    width: float,
    height: float,
    heading: str,
    body_lines: list[str],
    fill_token: str = "surface_50",
    heading_token: str = "forest_950",
) -> None:
    s = slide  # type: ignore[assignment]
    box = s.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    box.fill.solid()
    box.fill.fore_color.rgb = _rgb(fill_token)
    box.line.color.rgb = _rgb("border_200")

    tb = s.shapes.add_textbox(
        Inches(left + 0.18), Inches(top + 0.14), Inches(width - 0.36), Inches(height - 0.24)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = heading
    p0.font.size = Pt(15)
    p0.font.bold = True
    p0.font.color.rgb = _rgb(heading_token)

    for line in body_lines:
        p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(12.5)
        p.font.color.rgb = _rgb("ink_900")
        p.space_before = Pt(6)


def _build_slide_01_cover(
    prs: Presentation,
    ctx: ReportContext,
    brand_dir: Path | None,
    _chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5)
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = _rgb("forest_950")
    bg.line.fill.background()

    band = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(6.65), Inches(13.333), Inches(0.85)
    )
    band.fill.solid()
    band.fill.fore_color.rgb = _rgb("emerald_700")
    band.line.fill.background()

    if brand_dir is not None and (brand_dir / "verigreen-logo-dark.jpg").exists():
        slide.shapes.add_picture(
            str(brand_dir / "verigreen-logo-dark.jpg"), Inches(9.5), Inches(0.6), width=Inches(3.2)
        )

    tb = slide.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(8.4), Inches(4.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "VERIGREEN"
    p0.font.size = Pt(46)
    p0.font.bold = True
    p0.font.color.rgb = _rgb("amber_500")

    p1 = tf.add_paragraph()
    p1.text = "Proof-Verified Green Working Capital and SDG 12 Credit Triage"
    p1.font.size = Pt(28)
    p1.font.bold = True
    p1.font.color.rgb = _rgb("canvas_white")
    p1.space_before = Pt(12)

    p2 = tf.add_paragraph()
    p2.text = (
        f"Auditing {ctx.total_sovereigns} sovereigns, quarantining {ctx.quarantined_sovereigns_count} anomalies, "
        f"and pricing verified MSME climate credit across {ctx.underserved_green_alpha_africa_count} African Green Alpha markets."
    )
    p2.font.size = Pt(16)
    p2.font.color.rgb = _rgb("amber_100")
    p2.space_before = Pt(18)

    fb = slide.shapes.add_textbox(Inches(0.9), Inches(6.85), Inches(11.4), Inches(0.45))
    fp = fb.text_frame.paragraphs[0]
    fp.text = (
        f"10Alytics Global Hackathon 2026 | Track 2: Finance and UN SDG 12 | Authors: {ctx.author}"
    )
    fp.font.size = Pt(14)
    fp.font.bold = True
    fp.font.color.rgb = _rgb("canvas_white")


def _build_slide_02_problem(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    _chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "The Green Credit Blind Spot in Emerging Markets",
        "High resource efficiency meets scarce formal bank access and noisy ESG records",
        2,
        ctx.author,
    )
    _add_card(
        slide,
        0.55,
        1.5,
        5.9,
        2.4,
        "1. Capital Misallocation",
        [
            f"Mean African formal account ownership sits at {ctx.mean_africa_findex_account_pct:.2f}%.",
            f"{ctx.underserved_green_alpha_africa_count} of {ctx.africa_verified_count} verified African sovereigns hold high resource efficiency with lagging bank penetration.",
        ],
    )
    _add_card(
        slide,
        6.85,
        1.5,
        5.9,
        2.4,
        "2. Dirty Data and Greenwashing",
        [
            f"Unfiltered pools mix anomalies with clean firms: {ctx.quarantined_sovereigns_count} of {ctx.total_sovereigns} sovereigns fail completeness or outlier checks.",
            "Manual underwriting cannot catch forged utility receipts or impossible tariff claims at MSME scale.",
        ],
    )
    _add_card(
        slide,
        0.55,
        4.2,
        12.2,
        2.45,
        "3. VeriGreen Resolution",
        [
            "Isolate bad records in a MECE quarantine before capital scoring.",
            "Pair deterministic Adversarial Skeptic checks with Z3 formal covenant proofs and SHA-256 REA ledger sealing.",
        ],
        fill_token="amber_100",
    )


def _build_slide_03_architecture(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    _chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Five-Phase Bounded Autonomous Architecture",
        "LLM vision reads receipts; deterministic Python, LightGBM/XGBoost, and Z3 govern money",
        3,
        ctx.author,
    )
    steps = [
        (
            "Phase 1: Input Guard",
            "Sanitize receipt OCR text, block prompt injections, validate host/size caps.",
        ),
        (
            "Phase 2: Receipt Extract",
            "Investigator model parses structured kWh, diesel, spend, and revenue facts.",
        ),
        (
            "Phase 3: ML + SHAP",
            "Off-context LightGBM + XGBoost scoring with exact SHAP drivers.",
        ),
        (
            "Phase 4: Skeptic + Z3",
            "Adversarial Skeptic rules + missing-evidence check + Z3 formal solver.",
        ),
        (
            "Phase 5: HITL + REA",
            "Borrower rate-discount consent + SHA-256 hash-chained PostgreSQL ledger.",
        ),
    ]
    for i, (head, desc) in enumerate(steps):
        _add_card(slide, 0.55 + i * 2.48, 1.8, 2.34, 4.5, head, [desc])


def _embed_png(
    slide: object,
    chart_pngs: Mapping[str, Path] | None,
    key: str,
    left: float,
    top: float,
    width: float,
) -> bool:
    if chart_pngs is None:
        return False
    path = chart_pngs.get(key)
    if path is None or not path.exists():
        return False
    s = slide  # type: ignore[assignment]
    s.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))
    return True


def _build_slide_04_quarantine(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    pop_billions = ctx.total_population_covered / 1_000_000_000.0
    _add_banner(
        slide,
        "MECE Forensic Quarantine Before Allocation",
        f"Zero double counting across {ctx.total_sovereigns} sovereign records and {pop_billions:.2f} billion people covered",
        4,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "mece_quarantine_png", 0.55, 1.45, 6.2)
    _add_card(
        slide,
        6.95 if has_img else 0.55,
        1.45,
        5.8 if has_img else 5.9,
        2.35 if has_img else 5.1,
        "Pool Conservation Accounting",
        [
            f"Total Sovereign Pool: {ctx.total_sovereigns} | Verified: {ctx.verified_sovereigns_count} ({ctx.verified_share_pct:.1f}%)",
            f"Quarantined Outliers: {ctx.quarantined_sovereigns_count} ({ctx.quarantined_share_pct:.1f}%)",
            f"Conservation Error: {ctx.mece_conservation_error:.2e} | Ranking Flipped: {ctx.ranking_flipped}",
        ],
    )
    reasons = [
        f"- {r.get('reason_id', 'rule')}: {r.get('count', 0)} records"
        for r in ctx.quarantine_reasons[:6]
    ] or ["- Quarantine reason catalog tracked in data_defect_catalog.parquet"]
    _add_card(
        slide,
        6.95 if has_img else 6.85,
        4.0 if has_img else 1.5,
        5.8 if has_img else 5.9,
        2.65 if has_img else 5.1,
        "MECE Pool and Drop-In Inventory",
        reasons,
        fill_token="amber_100" if has_img else "canvas_white",
    )


def _build_slide_05_quadrants(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "4-Quadrant Capital Allocation Matrix",
        "Separating high-efficiency Underserved Green Alpha from high-access Brown Incumbents",
        5,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "quadrant_map_png", 0.55, 1.45, 6.1)
    if has_img:
        lines = [
            f"- {q.display_label}: Global {ctx.quadrant_counts_global.get(q.quadrant_id, 0)} | Africa {ctx.quadrant_counts_africa.get(q.quadrant_id, 0)}"
            for q in QUADRANTS
        ]
        _add_card(
            slide,
            6.9,
            1.45,
            5.88,
            5.2,
            "Verified Sovereign Distribution & Mandate",
            [
                *lines,
                f"Latest thresholds: Access >= {ctx.latest_threshold_axis1:.2f}%, Efficiency >= {ctx.latest_threshold_axis2:.2f}/100.",
                f"Africa holds {ctx.underserved_green_alpha_africa_count} Green Alpha markets vs {ctx.quadrant_counts_africa.get('green_leaders', 0)} Leaders.",
            ],
            fill_token="amber_100",
        )
        return
    coords = [(0.55, 1.55), (6.85, 1.55), (0.55, 4.25), (6.85, 4.25)]
    for q, (x, y) in zip(QUADRANTS, coords, strict=True):
        g = ctx.quadrant_counts_global.get(q.quadrant_id, 0)
        a = ctx.quadrant_counts_africa.get(q.quadrant_id, 0)
        _add_card(
            slide,
            x,
            y,
            5.9,
            2.45,
            f"{q.display_label}: Global {g} | Africa {a}",
            [q.strategy_summary],
            heading_token=q.color_token,
        )


def _build_slide_06_africa_alpha(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Africa Priority Pool: Underserved Green Alpha",
        f"{ctx.underserved_green_alpha_africa_count} verified African markets ready for proof-verified working capital",
        6,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "africa_alpha_png", 0.55, 1.45, 6.2)
    top_lines = [
        f"#{i + 1} {row.get('iso3', 'N/A')} ({row.get('country_name', '')}) - {float(row.get('axis2_resource_efficiency_score', row.get('green_efficiency_score', 0.0))):.2f}/100"
        for i, row in enumerate(
            (ctx.africa_top10_post_quarantine or ctx.top3_africa_post_quarantine)[:5]
        )
    ] or ["Top verified African Alpha scores computed from governed Gold mart."]
    _add_card(
        slide,
        6.95 if has_img else 0.55,
        1.45 if has_img else 1.6,
        5.8 if has_img else 5.9,
        2.85 if has_img else 4.9,
        "Post-Quarantine Africa Leaders",
        top_lines,
        fill_token="amber_100",
    )
    _add_card(
        slide,
        6.95 if has_img else 6.85,
        4.45 if has_img else 1.6,
        5.8 if has_img else 5.9,
        2.2 if has_img else 4.9,
        "African Macro Unit Baseline",
        [
            f"Mean Grid Carbon Intensity: {ctx.mean_africa_ember_gco2_per_kwh:.2f} gCO2e/kWh (Ember)",
            f"Mean Financial Account Access: {ctx.mean_africa_findex_account_pct:.2f}% (Findex 2025)",
            f"Africa Green Alpha Share: {ctx.africa_alpha_share_pct:.2f}% of verified Africa pool",
        ],
    )


def _build_slide_07_ml_ablation(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Dual-Axis ML Ablation and Fairness Audit",
        "Strict group cross-validation with UNEP and Ember external features lifting accuracy",
        7,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "ml_shap_png", 0.55, 1.45, 6.6)
    _add_card(
        slide,
        7.35 if has_img else 0.55,
        1.45 if has_img else 1.6,
        5.4 if has_img else 5.9,
        2.55 if has_img else 4.9,
        "Axis 1: Financial Access (LightGBM)",
        [
            f"StratifiedGroupKFold ROC-AUC: {ctx.axis1_core_roc_auc:.4f} -> {ctx.axis1_enriched_roc_auc:.4f}",
            f"PR-AUC: {ctx.axis1_core_pr_auc:.4f} -> {ctx.axis1_enriched_pr_auc:.4f} | Brier: {ctx.axis1_core_brier:.4f} -> {ctx.axis1_enriched_brier:.4f}",
            f"Disclosed parity gap: Africa {ctx.axis1_africa_gap:.4f}, Income {ctx.axis1_income_gap:.4f}",
        ],
    )
    _add_card(
        slide,
        7.35 if has_img else 6.85,
        4.15 if has_img else 1.6,
        5.4 if has_img else 5.9,
        2.5 if has_img else 4.9,
        "Axis 2: Resource Efficiency (XGBoost)",
        [
            f"GroupKFold RMSE: {ctx.axis2_core_rmse:.4f} -> {ctx.axis2_enriched_rmse:.4f}",
            f"GroupKFold R2: {ctx.axis2_group_core_r2:.4f} -> {ctx.axis2_group_enriched_r2:.4f} (KFold ref: {ctx.axis2_enriched_r2:.4f})",
            f"SHAP Error: A1 {ctx.axis1_max_additivity_error:.2e}, A2 {ctx.axis2_max_additivity_error:.2e}",
        ],
        fill_token="amber_100" if has_img else "surface_50",
    )


def _build_slide_08_skeptic_z3(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Adversarial Skeptic and Z3 Formal Covenants",
        "Zero prose hallucinations in credit pricing: mathematical proof or exact remediation hint",
        8,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "z3_discount_png", 6.95, 1.45, 5.8)
    covenants = [f"- {c.rule_id}: {c.plain_title}" for c in COVENANT_RULES]
    _add_card(
        slide,
        0.55,
        1.45,
        6.15 if has_img else 6.6,
        2.85 if has_img else 4.9,
        "Tracked Z3 SMT Covenants",
        covenants,
    )
    _add_card(
        slide,
        0.55 if has_img else 7.4,
        4.45 if has_img else 1.6,
        6.15 if has_img else 5.35,
        2.2 if has_img else 4.9,
        "Adversarial Forensic Checks",
        [
            "SK_ARITH & SK_TARIFF: line-item totals and regional kWh tariff band",
            "SK_REPLAY & SK_PHYSICAL: 72h pHash similarity and solar-vs-diesel ratio",
            "SK_TEMPORAL & SK_CLAIM_VS_ESG: EXIF/date order and peer intensity",
        ],
        fill_token="amber_100",
    )


def _build_slide_09_ontology(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Certified Semantic Layer and Hash-Chain Ledger",
        "Control vs. Treatment evaluation proving deterministic SQL governance",
        9,
        ctx.author,
    )
    has_img = _embed_png(slide, chart_pngs, "ontology_gold_png", 0.55, 1.45, 6.1)
    _add_card(
        slide,
        6.85 if has_img else 0.55,
        1.45 if has_img else 1.6,
        5.9,
        2.5 if has_img else 4.9,
        f"Auto Ontology Lift ({ctx.ontology_total_questions} Questions)",
        [
            f"Control Exact Match (Raw DDL): {ctx.ontology_control_exact * 100:.1f}%",
            f"Treatment Exact Match (Certified KPIs): {ctx.ontology_treatment_exact * 100:.1f}%",
            f"Unanswerable Refusal: {ctx.ontology_control_refusal * 100:.1f}% -> {ctx.ontology_treatment_refusal * 100:.1f}%",
        ],
    )
    _add_card(
        slide,
        6.85,
        4.1 if has_img else 1.6,
        5.9,
        2.55 if has_img else 4.9,
        "Gold-30 Safety & Hash-Chain REA Ledger",
        [
            f"Gold-30 Verdict Exact & Adversarial F1: {ctx.gold_eval_summary_metrics.get('adversarial_f1', 0.0):.4f} (0 false approve).",
            "verigreen_ontology_ro isolates semantic analytics under 15s statement timeout.",
            "verify_chain() detects any canonical ASCII SHA-256 payload mutation.",
        ],
        fill_token="amber_100" if has_img else "surface_50",
    )


def _build_slide_10_economics(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Borrower and Bank Unit Economics",
        "Continuous Z3 linear discount (10 bps per green point above 55, bounded 450 bps and 1300 bps floor)",
        10,
        ctx.author,
    )
    rows = ctx.portfolio_rows
    tot_p = sum(int(r.get("principal_usd", 0)) for r in rows)
    tot_sav = sum(float(r.get("monthly_savings_usd", 0.0)) for r in rows)
    tot_co2 = sum(float(r.get("monthly_co2_kg", 0.0)) for r in rows)
    has_img = _embed_png(slide, chart_pngs, "unit_econ_png", 0.55, 1.4, 5.95)
    if has_img:
        _add_card(
            slide,
            6.75,
            1.4,
            6.0,
            2.5,
            f"Modelled ${tot_p:,} MSME Portfolio Summary",
            [
                f"Total Monthly Interest Relief: ${tot_sav:.2f}/mo (${tot_sav * 12:.2f}/yr)",
                f"Total Verified Diesel Avoided: {tot_co2:.1f} kgCO2e/mo (2.68 kg/L factor)",
                "Continuous linear Z3 formula preserves 13.00% minimum bank floor.",
            ],
            fill_token="amber_100",
        )
        _add_card(
            slide,
            6.75,
            4.1,
            6.0,
            2.55,
            "Scenario Sensitivity (P25 / P50 / P75)",
            [
                "Conservative (P25): Score 68 -> 130 bps discount (16.70% effective APR)",
                "Base Case (P50): Score 75 -> 200 bps discount (16.00% effective APR)",
                "Stretch (P75): Score >= 84 -> 290 to 450 bps cap (13.50% to 15.10% APR)",
            ],
        )
        return
    _add_card(
        slide,
        0.55,
        1.6,
        3.85,
        4.9,
        "Conservative (P25)",
        [
            "Score 68 -> 130 bps discount",
            "16.70% effective APR (vs 18% base)",
            "Principal DSR <= 40% cap",
            "Bank floor 13.00% preserved",
        ],
    )
    _add_card(
        slide,
        4.74,
        1.6,
        3.85,
        4.9,
        "Base Case (P50)",
        [
            "Score 75 -> 200 bps discount",
            "16.00% effective APR",
            f"Modelled ${tot_p // 1000}K portfolio saves ${tot_sav:.2f}/mo (${tot_sav * 12:.2f}/yr)",
            "Verified receipt + 3m cashflow",
        ],
        fill_token="amber_100",
    )
    _add_card(
        slide,
        8.93,
        1.6,
        3.85,
        4.9,
        "Stretch (P75)",
        [
            "Score >= 84 -> 290 to 450 bps cap",
            "13.50% to 15.10% effective APR",
            "2.68 kgCO2e/L diesel displacement",
            "Full hash-chain REA seal",
        ],
    )


def _build_slide_11_roadmap(
    prs: Presentation,
    ctx: ReportContext,
    _brand_dir: Path | None,
    _chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "90-Day Commercial Rollout Plan",
        "Immediate integration path for commercial banks, microfinance lenders, and DFIs",
        11,
        ctx.author,
    )
    phases = build_roadmap_phases(ctx)
    for i, ph in enumerate(phases):
        _add_card(
            slide,
            0.55 + i * 4.18,
            1.65,
            3.92,
            4.9,
            f"{ph.horizon}: {ph.title}",
            [f"Owner: {ph.owner}", ph.deliverable, f"Target KPI: {ph.target_kpi}"],
        )


def _build_slide_12_live_platform(
    prs: Presentation,
    ctx: ReportContext,
    brand_dir: Path | None,
    _chart_pngs: Mapping[str, Path] | None = None,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_banner(
        slide,
        "Live Split-Screen Product and Zero-Key Judge Replay",
        "Next.js 16 Edge Scanner + Bank Command Center + 4 Signed Offline Replays",
        12,
        ctx.author,
    )
    _add_card(
        slide,
        0.55,
        1.45,
        5.9,
        2.5,
        "Citizen / MSME Edge Scanner (35%)",
        [
            "Hands-free Web Speech voice query + audio upload fallback.",
            "One-tap sample receipts and Z3 discount simulation.",
            "HITL consent card and downloadable SDG 12 impact receipt.",
        ],
    )
    _add_card(
        slide,
        6.85,
        1.45,
        5.9,
        2.5,
        "Bank / Regulator Command Center (65%)",
        [
            "Interactive 4-Quadrant triage and live Z3 What-If Slider.",
            "4 Zero-Key signed Judge Replays (lagos-coldchain-approved etc.).",
            "Certified Ontology drawer backed by read-only KPI views.",
        ],
        fill_token="amber_100",
    )
    if brand_dir is not None and (brand_dir / "verigreen-hero-banner.jpg").exists():
        slide.shapes.add_picture(
            str(brand_dir / "verigreen-hero-banner.jpg"),
            Inches(3.2),
            Inches(4.15),
            width=Inches(6.9),
        )


SLIDE_BUILDERS: tuple[
    Callable[[Presentation, ReportContext, Path | None, Mapping[str, Path] | None], None], ...
] = (
    _build_slide_01_cover,
    _build_slide_02_problem,
    _build_slide_03_architecture,
    _build_slide_04_quarantine,
    _build_slide_05_quadrants,
    _build_slide_06_africa_alpha,
    _build_slide_07_ml_ablation,
    _build_slide_08_skeptic_z3,
    _build_slide_09_ontology,
    _build_slide_10_economics,
    _build_slide_11_roadmap,
    _build_slide_12_live_platform,
)


def build_pitch_deck_pptx(
    ctx: ReportContext,
    out_path: Path,
    *,
    brand_dir: Path | None = None,
    chart_pngs: Mapping[str, Path] | None = None,
) -> Path:
    """Compile the strictly 12-slide VeriGreen Pitch Deck PowerPoint."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    now_utc = datetime.now(UTC).replace(tzinfo=None)
    prs.core_properties.author = ctx.author
    prs.core_properties.last_modified_by = ctx.author
    prs.core_properties.created = now_utc
    prs.core_properties.modified = now_utc
    prs.core_properties.title = "VeriGreen Pitch Deck (10Alytics Global Hackathon 2026)"

    for builder in SLIDE_BUILDERS:
        builder(prs, ctx, brand_dir, chart_pngs)

    prs.save(str(out_path))
    sanitize_ooxml_author(out_path, author=ctx.author)
    return out_path
