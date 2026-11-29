"""Hermetic deliverable compiler tests covering ReportContext, 13 SVGs, 7 PNGs, PDFs, layout audit, and OOXML."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from openpyxl import load_workbook
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from verigreen_domain import TEAM_AUTHORS
from verigreen_pipeline.reporting import ReportContext, build_all_deliverables
from verigreen_pipeline.reporting.context import compute_portfolio_rows
from verigreen_pipeline.reporting.pdf import render_all_pdfs
from verigreen_pipeline.reporting.svg import render_all_svgs

REPO = Path(__file__).resolve().parents[3]


def test_report_context_handles_empty_metrics_dict() -> None:
    """Empty metrics dictionaries must hydrate without KeyError or ZeroDivisionError."""
    ctx = ReportContext.from_metrics({})
    assert ctx.author == TEAM_AUTHORS
    assert ctx.total_sovereigns == 0
    assert ctx.verified_share_pct == 0.0
    assert ctx.quarantined_share_pct == 0.0
    assert ctx.africa_alpha_share_pct == 0.0


def test_report_context_load_default_populates_non_zero_governed_metrics() -> None:
    """Default repo hydration must read nested Gold, ML, SHAP, and Ontology JSON keys accurately."""
    ctx = ReportContext.load_default()
    assert ctx.total_sovereigns == 231
    assert ctx.verified_sovereigns_count == 156
    assert ctx.quarantined_sovereigns_count == 75
    assert ctx.underserved_green_alpha_global_count == 37
    assert ctx.underserved_green_alpha_africa_count == 18
    assert ctx.mece_conservation_error == 0.0
    assert ctx.axis1_enriched_roc_auc > 0.87
    assert ctx.axis2_enriched_rmse > 0.0
    assert len(ctx.shap_top_axis1) == 5 or len(ctx.shap_top_axis1) == 8
    assert len(ctx.shap_top_axis2) == 5 or len(ctx.shap_top_axis2) == 8
    assert ctx.top3_africa_post_quarantine[0]["iso3"] == "KEN"
    assert ctx.ontology_treatment_exact == 1.0
    assert ctx.gold_eval_total_cases == 30
    assert len(ctx.africa_top10_post_quarantine) == 10
    assert len(ctx.silver_defects_summary) == 12


def test_portfolio_ssot_monthly_savings() -> None:
    """Modelled portfolio rows must reconcile cleanly to exact monthly interest savings ($67.83)."""
    rows = compute_portfolio_rows()
    assert len(rows) == 4
    total_savings = round(sum(float(r["monthly_savings_usd"]) for r in rows), 2)
    assert total_savings == 67.83


def test_build_all_deliverables_hermetic_with_governed_context(tmp_path: Path) -> None:
    """Compile 13 SVGs, 7 PNGs, 4 PDFs, 12-slide PPTX, 6-tab XLSX, and offline HTML."""
    ctx = ReportContext.load_default()
    artifacts = build_all_deliverables(tmp_path, ctx=ctx, use_browser=False)

    svg_keys = (
        "mece_waterfall",
        "quadrant_comparison",
        "shap_drivers",
        "ablation_ontology",
        "africa_leaderboard",
        "covenant_discount",
        "calibration_reliability",
        "fairness_subgroups",
        "africa_top10_efficiency",
        "silver_data_defects",
        "portfolio_unit_economics",
        "gold_eval_scorecard",
        "ontology_case_grid",
    )
    for key in svg_keys:
        assert artifacts[key].is_file()

    png_keys = (
        "mece_quarantine_png",
        "quadrant_map_png",
        "africa_alpha_png",
        "ml_shap_png",
        "z3_discount_png",
        "ontology_gold_png",
        "unit_econ_png",
    )
    for key in png_keys:
        raw_png = artifacts[key].read_bytes()
        assert raw_png.startswith(b"\x89PNG\r\n\x1a\n")

    for key in (
        "executive_audit_pdf",
        "decision_brief_pdf",
        "technical_monograph_pdf",
        "pitch_deck_pdf",
    ):
        pdf_bytes = artifacts[key].read_bytes()
        assert f"/Author ({TEAM_AUTHORS})".encode("ascii") in pdf_bytes
        assert "\u2014".encode() not in pdf_bytes

    assert artifacts["pdf_layout_audit_json"].is_file()

    pitch_pdf_bytes = artifacts["pitch_deck_pdf"].read_bytes()
    assert pitch_pdf_bytes.count(b"/Type /Page\n") + pitch_pdf_bytes.count(b"/Type /Page ") <= 13

    waterfall_svg = artifacts["mece_waterfall"].read_text(encoding="utf-8")
    assert ">231<" in waterfall_svg
    assert ">156<" in waterfall_svg

    pptx_path = artifacts["pitch_deck_pptx"]
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 12
    assert prs.core_properties.author == TEAM_AUTHORS
    for slide_idx in range(3, 10):
        shapes = list(prs.slides[slide_idx].shapes)
        assert any(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in shapes)

    with zipfile.ZipFile(pptx_path, "r") as zf:
        core_xml = zf.read("docProps/core.xml").decode("utf-8")
        assert TEAM_AUTHORS in core_xml
        assert "python-pptx" not in core_xml

    xlsx_path = artifacts["financial_workbook_xlsx"]
    wb = load_workbook(str(xlsx_path), data_only=False)
    assert wb.properties.creator == TEAM_AUTHORS
    assert {
        "Executive_Summary",
        "MECE_Quarantine",
        "Unit_Economics",
        "ML_and_Ontology",
        "Africa_Top10",
        "Data_Defects",
    }.issubset(set(wb.sheetnames))

    unit_sheet = wb["Unit_Economics"]
    formulas = [
        str(cell.value)
        for row in unit_sheet.iter_rows()
        for cell in row
        if str(cell.value).startswith("=")
    ]
    assert any("SUM(" in f for f in formulas)
    assert any("SUMPRODUCT(" in f for f in formulas)
    assert any("IFERROR(" in f for f in formulas)
    assert any("MIN(450,INT(" in f for f in formulas)
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if val is not None:
                    assert not any(
                        err in str(val) for err in ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?")
                    )
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        core_xml = zf.read("docProps/core.xml").decode("utf-8")
        assert TEAM_AUTHORS in core_xml
        assert "openpyxl" not in core_xml

    html_text = artifacts["offline_simulator_html"].read_text(encoding="utf-8")
    assert f'<meta name="author" content="{TEAM_AUTHORS}" />' in html_text
    assert 'id="ssot-data"' in html_text
    assert "floorBps = 1300" in html_text
    assert ".innerHTML" not in html_text
    assert "\u2014" not in html_text


def test_governed_pdf_density_and_zero_overflow(tmp_path: Path) -> None:
    """Every compiled PDF must pass page-count, fill-ratio, and zero-overflow gates."""
    ctx = ReportContext.load_default(REPO)
    charts = render_all_svgs(ctx, tmp_path / "charts")
    pdfs = render_all_pdfs(
        ctx,
        tmp_path,
        charts,
        use_browser=False,
        brand_dir=REPO / "apps" / "web" / "public" / "brand",
    )
    audit = json.loads(pdfs["pdf_layout_audit_json"].read_text(encoding="utf-8"))
    docs = audit["documents"]

    deck = docs["VeriGreen_Pitch_Deck.pdf"]
    assert deck["page_count"] == 12
    assert deck["min_fill"] >= 0.80
    assert deck["max_overflow_mm"] == 0.0

    brief = docs["VeriGreen_Decision_Brief.pdf"]
    assert brief["page_count"] == 2
    assert brief["min_fill"] >= 0.80
    assert brief["max_overflow_mm"] == 0.0

    audit_rep = docs["VeriGreen_Executive_Audit_Report.pdf"]
    assert audit_rep["page_count"] == 8
    assert audit_rep["min_non_final_fill"] >= 0.75
    assert audit_rep["final_fill"] >= 0.50
    assert audit_rep["max_overflow_mm"] == 0.0

    mono = docs["VeriGreen_Technical_Monograph.pdf"]
    assert 8 <= mono["page_count"] <= 10
    assert mono["min_non_final_fill"] >= 0.75
    assert mono["final_fill"] >= 0.50
    assert mono["max_overflow_mm"] == 0.0


def test_build_all_deliverables_with_empty_context(tmp_path: Path) -> None:
    """Empty ReportContext must compile all deliverables without ZeroDivisionError or empty-max crash."""
    empty_ctx = ReportContext.from_metrics({})
    artifacts = build_all_deliverables(tmp_path, ctx=empty_ctx, use_browser=False)
    for key in (
        "executive_audit_pdf",
        "decision_brief_pdf",
        "technical_monograph_pdf",
        "pitch_deck_pdf",
        "pitch_deck_pptx",
        "financial_workbook_xlsx",
    ):
        assert artifacts[key].is_file()
        assert artifacts[key].stat().st_size > 0
