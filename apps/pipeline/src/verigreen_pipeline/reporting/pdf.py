"""PDF compilers with ISO 32000-1 ASCII Gabriel Okundaye author stamping."""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF

from verigreen_domain.schemas import COVENANT_RULES, QUADRANTS
from verigreen_domain.viz.theme import hex_to_rgb
from verigreen_pipeline.reporting.context import ReportContext, build_roadmap_phases


class _VeriGreenPDF(FPDF):
    def __init__(self, doc_title: str, author: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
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


def _new_pdf(title: str, ctx: ReportContext) -> _VeriGreenPDF:
    pdf = _VeriGreenPDF(doc_title=title, author=ctx.author)
    pdf.set_margins(12, 16, 12)
    pdf.set_title(title)
    pdf.set_author(ctx.author)
    pdf.add_page()
    return pdf


def _render_audit_report(ctx: ReportContext, out_path: Path) -> Path:
    title = "VeriGreen Executive Audit and Quarantine Report"
    pdf = _new_pdf(title, ctx)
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
    _heading(pdf, "2. 4-Quadrant Capital Allocation")
    for q in QUADRANTS:
        g = ctx.quadrant_counts_global.get(q.quadrant_id, 0)
        a = ctx.quadrant_counts_africa.get(q.quadrant_id, 0)
        _para(pdf, f"{q.display_label}: Global {g}, Africa {a}. {q.strategy_summary}")

    _heading(pdf, "3. Verification Integrity and ML Ablation")
    _para(
        pdf,
        f"LightGBM Axis 1 StratifiedGroupKFold ROC-AUC rises from {ctx.axis1_core_roc_auc:.4f} (Core) to "
        f"{ctx.axis1_enriched_roc_auc:.4f} (Enriched with UNEP and Ember). Certified Ontology SQL evaluation across "
        f"{ctx.ontology_total_questions} questions raises exact match from {ctx.ontology_control_exact * 100:.1f}% "
        f"to {ctx.ontology_treatment_exact * 100:.1f}%.",
    )
    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_decision_brief(ctx: ReportContext, out_path: Path) -> Path:
    title = "VeriGreen 2-Page CFO and Credit Committee Decision Brief"
    pdf = _new_pdf(title, ctx)
    _heading(pdf, "Page 1: Capital Opportunity and Proof Gate")
    _para(
        pdf,
        f"Across {ctx.africa_verified_count} verified African sovereigns, average formal financial account ownership "
        f"is {ctx.mean_africa_findex_account_pct:.2f}%, yet {ctx.underserved_green_alpha_africa_count} markets sit in "
        f"Underserved Green Alpha. VeriGreen bridges this gap using proof-verified underwriting.",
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
    _heading(pdf, "Formal Z3 Covenant Rules")
    for c in COVENANT_RULES:
        _para(pdf, f"- {c.plain_title} ({c.rule_id}): {c.remediation_hint}")

    pdf.add_page()
    _heading(pdf, "Page 2: 90-Day Commercial Deployment Plan")
    for ph in build_roadmap_phases(ctx):
        _para(
            pdf,
            f"{ph.horizon} - {ph.title} ({ph.owner}): {ph.deliverable} Target KPI: {ph.target_kpi}",
        )

    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_technical_monograph(ctx: ReportContext, out_path: Path) -> Path:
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
    _heading(pdf, "3. Ontology and Ledger Cryptography")
    _para(
        pdf,
        f"Certified semantic views lift SQL exact match from {ctx.ontology_control_exact * 100:.1f}% to "
        f"{ctx.ontology_treatment_exact * 100:.1f}% with {ctx.ontology_treatment_refusal * 100:.1f}% refusal on "
        f"unanswerable prompts. Every underwriting decision appends an ASCII canonical SHA-256 chain link.",
    )
    pdf.output(str(out_path))
    stamp_pdf_metadata(out_path, title=title, author=ctx.author)
    return out_path


def _render_pitch_deck_pdf(ctx: ReportContext, out_path: Path) -> Path:
    title = "VeriGreen 12-Slide Executive Pitch Deck"
    pdf = _VeriGreenPDF(doc_title=title, author=ctx.author)
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(14, 18, 14)
    pdf.set_title(title)
    pdf.set_author(ctx.author)

    slides = [
        (
            "1. VeriGreen",
            f"Proof-verified green working capital across {ctx.verified_sovereigns_count} verified sovereigns and {ctx.underserved_green_alpha_africa_count} African Green Alpha markets.",
        ),
        (
            "2. Capital Blind Spot",
            f"Africa mean formal account access is {ctx.mean_africa_findex_account_pct:.2f}%, leaving efficient MSMEs excluded.",
        ),
        (
            "3. 5-Phase Guarded Loop",
            "OCR Input Guard -> Vision Receipt Extract -> ML + SHAP -> Deterministic Skeptic + Z3 -> HITL + REA Ledger.",
        ),
        (
            "4. MECE Quarantine",
            f"{ctx.quarantined_sovereigns_count} anomalies quarantined out of {ctx.total_sovereigns} total sovereigns; conservation error {ctx.mece_conservation_error:.2e}.",
        ),
        (
            "5. 4-Quadrant Allocation",
            f"Global Alpha {ctx.underserved_green_alpha_global_count}, Leaders {ctx.quadrant_counts_global.get('green_leaders', 0)}, Brown {ctx.quadrant_counts_global.get('brown_incumbents', 0)}, Structural {ctx.quadrant_counts_global.get('structural_priority', 0)}.",
        ),
        (
            "6. Africa Alpha Focus",
            f"Post-quarantine verified leaders in Africa plus {ctx.mean_africa_ember_gco2_per_kwh:.2f} gCO2e/kWh Ember grid factor.",
        ),
        (
            "7. ML Ablation + SHAP",
            f"Axis 1 ROC-AUC {ctx.axis1_core_roc_auc:.4f} -> {ctx.axis1_enriched_roc_auc:.4f}; Axis 2 RMSE {ctx.axis2_core_rmse:.4f} -> {ctx.axis2_enriched_rmse:.4f}.",
        ),
        (
            "8. Skeptic + Z3 Proofs",
            "Six deterministic forensic rules paired with Z3 SMT unsat-core remediation hints.",
        ),
        (
            "9. Certified Ontology + REA",
            f"Ontology exact match {ctx.ontology_treatment_exact * 100:.1f}% vs {ctx.ontology_control_exact * 100:.1f}% raw DDL; SHA-256 ledger chaining.",
        ),
        (
            "10. Unit Economics",
            "Conservative (P25) 150 bps, Base Case (P50) 300 bps, Stretch (P75) 450 bps capped green discount.",
        ),
        (
            "11. 90-Day Rollout",
            "Pilot receipt capture (Days 1-30), core banking webhook (Days 31-60), DFI liquidity scale (Days 61-90).",
        ),
        (
            "12. Live Platform + Replays",
            "Split-screen Next.js 16 Edge Scanner and Bank Command Center with 4 zero-key judge replays.",
        ),
    ]
    for heading_text, body_text in slides:
        pdf.add_page()
        _heading(pdf, heading_text)
        _para(pdf, body_text)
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
) -> dict[str, Path]:
    """Render all 4 executive PDFs with strict Gabriel Okundaye author stamping."""
    _ = chart_paths, use_browser
    reports_dir.mkdir(parents=True, exist_ok=True)
    return {
        "audit_report_pdf": _render_audit_report(
            ctx, reports_dir / "VeriGreen_Executive_Audit_Report.pdf"
        ),
        "decision_brief_pdf": _render_decision_brief(
            ctx, reports_dir / "VeriGreen_Decision_Brief.pdf"
        ),
        "technical_monograph_pdf": _render_technical_monograph(
            ctx, reports_dir / "VeriGreen_Technical_Monograph.pdf"
        ),
        "pitch_deck_pdf": _render_pitch_deck_pdf(ctx, reports_dir / "VeriGreen_Pitch_Deck.pdf"),
    }
