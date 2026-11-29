"""Visual PDF compilers embedding SVGs, brand lockups, and ISO 32000-1 author stamping."""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF

from verigreen_domain.schemas import COVENANT_RULES, QUADRANTS
from verigreen_domain.viz.theme import hex_to_rgb
from verigreen_pipeline.reporting.context import ReportContext, build_roadmap_phases


class _VeriGreenPDF(FPDF):
    def __init__(self, doc_title: str, author: str, *, orientation: str = "P") -> None:
        super().__init__(orientation=orientation, unit="mm", format="A4")
        self.doc_title = doc_title
        self.author_name = author
        self.set_auto_page_break(auto=True, margin=16)

    def header(self) -> None:
        r, g, b = hex_to_rgb("forest_950")
        self.set_fill_color(r, g, b)
        self.rect(0, 0, self.w, 12, style="F")
        wr, wg, wb = hex_to_rgb("canvas_white")
        self.set_text_color(wr, wg, wb)
        self.set_font("Helvetica", "B", 9)
        self.set_xy(12, 3.5)
        self.cell(0, 5, self.doc_title)
        self.ln(11)
        ir, ig, ib = hex_to_rgb("ink_900")
        self.set_text_color(ir, ig, ib)

    def footer(self) -> None:
        self.set_y(-12)
        mr, mg, mb = hex_to_rgb("ink_600")
        self.set_text_color(mr, mg, mb)
        self.set_font("Helvetica", "", 8)
        self.cell(
            0,
            5,
            f"VeriGreen SSOT Report | Author: {self.author_name} | Page {self.page_no()}",
            align="R",
        )


def stamp_pdf_metadata(pdf_path: Path, *, title: str, author: str = "Gabriel Okundaye") -> None:
    """Append an ISO 32000-1 incremental update so /Author (Gabriel Okundaye) is exact ASCII."""
    raw = pdf_path.read_bytes()
    if b"/Author (Gabriel Okundaye)" in raw and author == "Gabriel Okundaye":
        return

    safe_title = (
        title.replace("(", "[").replace(")", "]").encode("ascii", "replace").decode("ascii")
    )
    safe_author = (
        author.replace("(", "[").replace(")", "]").encode("ascii", "replace").decode("ascii")
    )

    trailer_match = re.search(
        rb"trailer\s*<<(.*?)>>\s*startxref\s*(\d+)\s*%%EOF\s*$",
        raw,
        flags=re.DOTALL,
    )
    if trailer_match is None:
        return

    trailer_dict = trailer_match.group(1)
    prev_xref = trailer_match.group(2)
    size_match = re.search(rb"/Size\s+(\d+)", trailer_dict)
    root_match = re.search(rb"/Root\s+(\d+\s+\d+\s+R)", trailer_dict)
    if size_match is None or root_match is None:
        return

    new_obj_num = int(size_match.group(1))
    root_ref = root_match.group(1).decode("ascii")
    prev_off = int(prev_xref)

    obj_offset = len(raw)
    info_obj = (
        f"\n{new_obj_num} 0 obj\n"
        f"<< /Author ({safe_author}) /Title ({safe_title}) /Producer (VeriGreen Compiler) >>\n"
        f"endobj\n"
    ).encode("ascii")
    xref_offset = obj_offset + len(info_obj)
    xref_block = (
        f"xref\n"
        f"0 1\n"
        f"0000000000 65535 f \n"
        f"{new_obj_num} 1\n"
        f"{obj_offset + 1:010d} 00000 n \n"
        f"trailer\n"
        f"<< /Size {new_obj_num + 1} /Root {root_ref} /Info {new_obj_num} 0 R /Prev {prev_off} >>\n"
        f"startxref\n"
        f"{xref_offset}\n"
        f"%%EOF\n"
    ).encode("ascii")
    pdf_path.write_bytes(raw + info_obj + xref_block)


def _heading(pdf: FPDF, text: str) -> None:
    r, g, b = hex_to_rgb("forest_950")
    pdf.set_text_color(r, g, b)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
    ir, ig, ib = hex_to_rgb("ink_900")
    pdf.set_text_color(ir, ig, ib)
    pdf.set_font("Helvetica", "", 10)


def _para(pdf: FPDF, text: str) -> None:
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5.2, text)
    pdf.ln(1.8)


def _embed_chart(
    pdf: FPDF, chart_paths: dict[str, Path], key: str, width_mm: float = 180.0
) -> None:
    path = chart_paths.get(key)
    if path is not None and path.exists():
        pdf.image(str(path), w=width_mm)
        pdf.ln(3)


def _kpi_row(pdf: FPDF, items: list[tuple[str, str]]) -> None:
    sr, sg, sb = hex_to_rgb("surface_50")
    br, bg, bb = hex_to_rgb("border_200")
    fr, fg, fb = hex_to_rgb("forest_900")
    mr, mg, mb = hex_to_rgb("ink_600")
    width = (pdf.w - 24 - (len(items) - 1) * 4) / max(len(items), 1)
    y0 = pdf.get_y()
    for idx, (lbl, val) in enumerate(items):
        x = 12 + idx * (width + 4)
        pdf.set_fill_color(sr, sg, sb)
        pdf.set_draw_color(br, bg, bb)
        pdf.rect(x, y0, width, 16, style="DF")
        pdf.set_xy(x + 2, y0 + 2)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(mr, mg, mb)
        pdf.cell(width - 4, 4, lbl)
        pdf.set_xy(x + 2, y0 + 7.5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(fr, fg, fb)
        pdf.cell(width - 4, 6, val)
    pdf.set_y(y0 + 20)
    ir, ig, ib = hex_to_rgb("ink_900")
    pdf.set_text_color(ir, ig, ib)


def _new_pdf(title: str, ctx: ReportContext, *, orientation: str = "P") -> _VeriGreenPDF:
    pdf = _VeriGreenPDF(doc_title=title, author=ctx.author, orientation=orientation)
    pdf.set_margins(12, 16, 12)
    pdf.set_title(title)
    pdf.set_author(ctx.author)
    pdf.add_page()
    return pdf


def _render_audit_report(
    ctx: ReportContext,
    out_path: Path,
    chart_paths: dict[str, Path],
    brand_dir: Path | None,
) -> Path:
    title = "VeriGreen Executive Audit and Quarantine Report"
    pdf = _new_pdf(title, ctx)
    if brand_dir is not None and (brand_dir / "verigreen-logo-light.jpg").exists():
        pdf.image(str(brand_dir / "verigreen-logo-light.jpg"), w=48)
        pdf.ln(3)

    _heading(pdf, "1. Executive Decision Summary")
    _para(
        pdf,
        f"VeriGreen evaluates {ctx.total_sovereigns} sovereign records across global open datasets before "
        f"releasing green working-capital allocations. Explicit quarantine rules isolate "
        f"{ctx.quarantined_sovereigns_count} incomplete or statistical outlier sovereigns, leaving "
        f"{ctx.verified_sovereigns_count} verified records with exact MECE conservation error "
        f"{ctx.mece_conservation_error:.2e}.",
    )
    _kpi_row(
        pdf,
        [
            ("Verified Sovereigns", f"{ctx.verified_sovereigns_count}/{ctx.total_sovereigns}"),
            ("Quarantined", str(ctx.quarantined_sovereigns_count)),
            ("Africa Alpha", str(ctx.underserved_green_alpha_africa_count)),
            ("Africa Grid", f"{ctx.mean_africa_ember_gco2_per_kwh:.1f} gCO2/kWh"),
        ],
    )
    _embed_chart(pdf, chart_paths, "mece_waterfall", width_mm=184)

    pdf.add_page()
    _heading(pdf, "2. 4-Quadrant Capital Allocation (Global vs. Africa)")
    for q in QUADRANTS:
        g = ctx.quadrant_counts_global.get(q.quadrant_id, 0)
        a = ctx.quadrant_counts_africa.get(q.quadrant_id, 0)
        _para(pdf, f"{q.display_label}: Global {g}, Africa {a}. {q.strategy_summary}")
    _embed_chart(pdf, chart_paths, "quadrant_comparison", width_mm=184)
    _embed_chart(pdf, chart_paths, "africa_leaderboard", width_mm=184)

    pdf.add_page()
    _heading(pdf, "3. Dual-Axis ML Ablation, SHAP Drivers, and Ontology Lift")
    _para(
        pdf,
        f"LightGBM Axis 1 StratifiedGroupKFold ROC-AUC rises from {ctx.axis1_core_roc_auc:.4f} (Core) to "
        f"{ctx.axis1_enriched_roc_auc:.4f} (Enriched with UNEP and Ember). Certified Ontology SQL evaluation across "
        f"{ctx.ontology_total_questions} questions raises exact match from {ctx.ontology_control_exact * 100:.1f}% "
        f"to {ctx.ontology_treatment_exact * 100:.1f}%.",
    )
    _embed_chart(pdf, chart_paths, "shap_drivers", width_mm=184)
    _embed_chart(pdf, chart_paths, "ablation_ontology", width_mm=184)

    pdf.add_page()
    _heading(pdf, "4. Formal Z3 Covenants and 90-Day Commercial Rollout")
    _embed_chart(pdf, chart_paths, "covenant_discount", width_mm=180)
    for ph in build_roadmap_phases(ctx):
        _para(
            pdf, f"{ph.horizon} ({ph.owner}): {ph.title}. {ph.deliverable} Target: {ph.target_kpi}"
        )

    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_decision_brief(
    ctx: ReportContext,
    out_path: Path,
    chart_paths: dict[str, Path],
) -> Path:
    title = "VeriGreen 2-Page CFO and Credit Committee Decision Brief"
    pdf = _new_pdf(title, ctx)
    _heading(pdf, "Page 1: Capital Opportunity, Quarantine Gate, and Top African Alpha")
    _para(
        pdf,
        f"Across {ctx.africa_verified_count} verified African sovereigns, average formal financial account ownership "
        f"is {ctx.mean_africa_findex_account_pct:.2f}%, yet {ctx.underserved_green_alpha_africa_count} markets sit in "
        f"Underserved Green Alpha. Modelled across four MSMEs ($36,000), continuous Z3 pricing delivers "
        f"$67.83 monthly ($813.96 annual) borrower interest savings.",
    )
    _kpi_row(
        pdf,
        [
            ("Global Alpha", str(ctx.underserved_green_alpha_global_count)),
            ("Africa Alpha", str(ctx.underserved_green_alpha_africa_count)),
            ("Max Discount", "450 bps"),
            ("DSR Cap", "<= 40%"),
        ],
    )
    _embed_chart(pdf, chart_paths, "mece_waterfall", width_mm=182)
    _embed_chart(pdf, chart_paths, "africa_leaderboard", width_mm=182)

    pdf.add_page()
    _heading(pdf, "Page 2: Formal Z3 Covenant Rules and 90-Day Rollout")
    for c in COVENANT_RULES:
        _para(pdf, f"- {c.plain_title} ({c.rule_id}): {c.remediation_hint}")
    _heading(pdf, "Commercial Execution Roadmap")
    for ph in build_roadmap_phases(ctx):
        _para(
            pdf,
            f"{ph.horizon} - {ph.title} ({ph.owner}): {ph.deliverable} Target KPI: {ph.target_kpi}",
        )

    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_technical_monograph(
    ctx: ReportContext,
    out_path: Path,
    chart_paths: dict[str, Path],
) -> Path:
    title = "VeriGreen Technical Appendix and Verification Monograph"
    pdf = _new_pdf(title, ctx)
    _heading(pdf, "1. Medallion SSOT and Dual-Axis Modeling")
    _para(
        pdf,
        f"Panel integrity preserves dual baselines (source baseline vs. imputed adjusted) and backward causal joins "
        f"(macro_year <= target_year). Axis 1 LightGBM achieves {ctx.axis1_enriched_roc_auc:.4f} ROC-AUC "
        f"(Brier {ctx.axis1_enriched_brier:.4f}) while Axis 2 XGBoost records GroupKFold RMSE "
        f"{ctx.axis2_enriched_rmse:.4f}. Maximum SHAP additivity error stays bounded at "
        f"{max(ctx.axis1_max_additivity_error, ctx.axis2_max_additivity_error):.2e}.",
    )
    _heading(pdf, "2. Top SHAP Features (Out-of-Fold)")
    for row in ctx.shap_top_axis1[:5]:
        _para(
            pdf,
            f"Axis 1: {row.get('label', row.get('feature'))} = {float(row.get('mean_abs_shap', 0.0)):.4f}",
        )
    for row in ctx.shap_top_axis2[:5]:
        _para(
            pdf,
            f"Axis 2: {row.get('label', row.get('feature'))} = {float(row.get('mean_abs_shap', 0.0)):.4f}",
        )
    _embed_chart(pdf, chart_paths, "shap_drivers", width_mm=184)

    pdf.add_page()
    _heading(pdf, "3. Ontology Lift, Z3 Pricing, and Hash-Chain Cryptography")
    _para(
        pdf,
        f"Certified semantic views lift SQL exact match from {ctx.ontology_control_exact * 100:.1f}% to "
        f"{ctx.ontology_treatment_exact * 100:.1f}% with {ctx.ontology_treatment_refusal * 100:.1f}% refusal on "
        f"unanswerable prompts. Every underwriting decision appends an ASCII canonical SHA-256 chain link.",
    )
    _embed_chart(pdf, chart_paths, "ablation_ontology", width_mm=184)
    _embed_chart(pdf, chart_paths, "covenant_discount", width_mm=184)

    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_pitch_deck_pdf(
    ctx: ReportContext,
    out_path: Path,
    chart_paths: dict[str, Path],
    brand_dir: Path | None,
) -> Path:
    title = "VeriGreen 12-Slide Executive Pitch Deck"
    pdf = _VeriGreenPDF(doc_title=title, author=ctx.author, orientation="L")
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(14, 18, 14)
    pdf.set_title(title)
    pdf.set_author(ctx.author)

    slides: list[tuple[str, str, str | None]] = [
        (
            "1. VeriGreen",
            f"Proof-verified green working capital across {ctx.verified_sovereigns_count} verified sovereigns and {ctx.underserved_green_alpha_africa_count} African Green Alpha markets.",
            None,
        ),
        (
            "2. Capital Blind Spot",
            f"Africa mean formal account access is {ctx.mean_africa_findex_account_pct:.2f}%, leaving resource-efficient MSMEs excluded.",
            None,
        ),
        (
            "3. Five-Phase Guarded Loop",
            "OCR Input Guard -> Vision Receipt Extract -> Dual-Axis ML + SHAP -> Deterministic Skeptic + Z3 -> HITL + REA Ledger.",
            None,
        ),
        (
            "4. MECE Quarantine",
            f"{ctx.quarantined_sovereigns_count} anomalies quarantined out of {ctx.total_sovereigns} total sovereigns; conservation error {ctx.mece_conservation_error:.2e}.",
            "mece_waterfall",
        ),
        (
            "5. 4-Quadrant Allocation",
            f"Global Alpha {ctx.underserved_green_alpha_global_count}, Leaders {ctx.quadrant_counts_global.get('green_leaders', 0)}, Brown {ctx.quadrant_counts_global.get('brown_incumbents', 0)}, Structural {ctx.quadrant_counts_global.get('structural_priority', 0)}.",
            "quadrant_comparison",
        ),
        (
            "6. Africa Alpha Focus",
            f"Post-quarantine African leaders paired with {ctx.mean_africa_ember_gco2_per_kwh:.2f} gCO2e/kWh Ember grid baseline.",
            "africa_leaderboard",
        ),
        (
            "7. ML Ablation + SHAP",
            f"Axis 1 ROC-AUC {ctx.axis1_core_roc_auc:.4f} -> {ctx.axis1_enriched_roc_auc:.4f}; Axis 2 RMSE {ctx.axis2_core_rmse:.4f} -> {ctx.axis2_enriched_rmse:.4f}.",
            "shap_drivers",
        ),
        (
            "8. Skeptic + Z3 Proofs",
            "Six deterministic forensic rules paired with Z3 SMT unsat-core remediation hints.",
            "covenant_discount",
        ),
        (
            "9. Certified Ontology + REA",
            f"Ontology exact match {ctx.ontology_treatment_exact * 100:.1f}% vs {ctx.ontology_control_exact * 100:.1f}% raw DDL; SHA-256 ledger chaining.",
            "ablation_ontology",
        ),
        (
            "10. Borrower Unit Economics",
            "Continuous Z3 discount: int((green_score - 55) * 10) capped at 450 bps, 1300 bps bank floor, $813.96/yr savings on $36K portfolio.",
            None,
        ),
        (
            "11. 90-Day Commercial Rollout",
            "Pilot receipt capture (Days 1-30), core banking webhook (Days 31-60), DFI liquidity scale (Days 61-90).",
            None,
        ),
        (
            "12. Live Platform and Zero-Key Replay",
            "Split-screen Next.js 16 Edge Scanner and Bank Command Center with 4 zero-key judge replays.",
            None,
        ),
    ]
    for idx, (heading_text, body_text, chart_key) in enumerate(slides, start=1):
        pdf.add_page()
        _heading(pdf, heading_text)
        _para(pdf, body_text)
        if chart_key is not None:
            _embed_chart(pdf, chart_paths, chart_key, width_mm=210)
        elif (
            idx == 12
            and brand_dir is not None
            and (brand_dir / "verigreen-hero-banner.jpg").exists()
        ):
            pdf.image(str(brand_dir / "verigreen-hero-banner.jpg"), w=200)

    assert pdf.page_no() == 12
    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def render_all_pdfs(
    ctx: ReportContext,
    reports_dir: Path,
    chart_paths: dict[str, Path] | None = None,
    *,
    use_browser: bool = True,
    brand_dir: Path | None = None,
) -> dict[str, Path]:
    """Render all 4 executive PDFs with embedded SVGs and strict Gabriel Okundaye stamping."""
    _ = use_browser
    charts = chart_paths or {}
    reports_dir.mkdir(parents=True, exist_ok=True)
    return {
        "audit_report_pdf": _render_audit_report(
            ctx, reports_dir / "VeriGreen_Executive_Audit_Report.pdf", charts, brand_dir
        ),
        "decision_brief_pdf": _render_decision_brief(
            ctx, reports_dir / "VeriGreen_Decision_Brief.pdf", charts
        ),
        "technical_monograph_pdf": _render_technical_monograph(
            ctx, reports_dir / "VeriGreen_Technical_Monograph.pdf", charts
        ),
        "pitch_deck_pdf": _render_pitch_deck_pdf(
            ctx, reports_dir / "VeriGreen_Pitch_Deck.pdf", charts, brand_dir
        ),
    }
