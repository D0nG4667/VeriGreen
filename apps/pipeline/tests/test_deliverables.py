"""Hermetic deliverable compiler tests covering empty ReportContext, default SSOT load, formulas, PDFs, and OOXML."""

from __future__ import annotations

import zipfile
from pathlib import Path

from openpyxl import load_workbook
from pptx import Presentation

from verigreen_domain import TEAM_AUTHORS
from verigreen_pipeline.reporting import ReportContext, build_all_deliverables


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
    assert len(ctx.shap_top_axis1) == 5
    assert len(ctx.shap_top_axis2) == 5
    assert ctx.top3_africa_post_quarantine[0]["iso3"] == "KEN"
    assert ctx.ontology_treatment_exact == 1.0


def test_build_all_deliverables_hermetic_with_minimal_context(tmp_path: Path) -> None:
    """Compile SVGs, 4 PDFs, 12-slide PPTX, dynamic XLSX, and zero-innerHTML simulator."""
    ctx = ReportContext.load_default()
    artifacts = build_all_deliverables(tmp_path, ctx=ctx, use_browser=False)

    for key in (
        "audit_report_pdf",
        "decision_brief_pdf",
        "technical_monograph_pdf",
        "pitch_deck_pdf",
    ):
        pdf_bytes = artifacts[key].read_bytes()
        assert f"/Author ({TEAM_AUTHORS})".encode("ascii") in pdf_bytes
        assert "\u2014".encode() not in pdf_bytes

    pitch_pdf_bytes = artifacts["pitch_deck_pdf"].read_bytes()
    assert pitch_pdf_bytes.count(b"/Type /Page\n") + pitch_pdf_bytes.count(b"/Type /Page ") <= 13

    waterfall_svg = artifacts["mece_waterfall"].read_text(encoding="utf-8")
    assert ">231<" in waterfall_svg
    assert ">156<" in waterfall_svg

    pptx_path = artifacts["pitch_deck_pptx"]
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 12
    assert prs.core_properties.author == TEAM_AUTHORS
    with zipfile.ZipFile(pptx_path, "r") as zf:
        core_xml = zf.read("docProps/core.xml").decode("utf-8")
        assert TEAM_AUTHORS in core_xml
        assert "python-pptx" not in core_xml

    xlsx_path = artifacts["financial_workbook_xlsx"]
    wb = load_workbook(str(xlsx_path), data_only=False)
    assert wb.properties.creator == TEAM_AUTHORS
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
