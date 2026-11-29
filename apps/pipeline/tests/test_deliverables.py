"""Hermetic deliverable compiler tests covering empty ReportContext, formulas, PDFs, and OOXML."""

from __future__ import annotations

import zipfile
from pathlib import Path

from openpyxl import load_workbook
from pptx import Presentation

from verigreen_pipeline.reporting import ReportContext, build_all_deliverables


def test_report_context_handles_empty_metrics_dict() -> None:
    """Empty metrics dictionaries must hydrate without KeyError or ZeroDivisionError."""
    ctx = ReportContext.from_metrics({})
    assert ctx.author == "Gabriel Okundaye"
    assert ctx.total_sovereigns == 0
    assert ctx.verified_share_pct == 0.0
    assert ctx.quarantined_share_pct == 0.0
    assert ctx.africa_alpha_share_pct == 0.0


def test_build_all_deliverables_hermetic_with_minimal_context(tmp_path: Path) -> None:
    """Compile SVGs, 4 PDFs, 12-slide PPTX, dynamic XLSX, and zero-innerHTML simulator."""
    ctx = ReportContext.from_metrics(
        {
            "total_sovereigns": 231,
            "verified_sovereigns_count": 156,
            "quarantined_sovereigns_count": 75,
            "africa_verified_count": 47,
            "underserved_green_alpha_global_count": 37,
            "underserved_green_alpha_africa_count": 18,
            "mean_africa_ember_gco2_per_kwh": 391.01,
            "mean_africa_findex_account_pct": 48.93,
            "total_population_covered": 8195057673.0,
            "mece_conservation_error": 0.0,
            "quadrant_counts_global": {
                "underserved_green_alpha": 37,
                "green_leaders": 41,
                "brown_incumbents": 37,
                "structural_priority": 41,
            },
            "quadrant_counts_africa": {
                "underserved_green_alpha": 18,
                "green_leaders": 0,
                "brown_incumbents": 4,
                "structural_priority": 25,
            },
        }
    )

    artifacts = build_all_deliverables(tmp_path, ctx=ctx, use_browser=False)

    # 1. Author bytes & 12-page Pitch Deck cap in PDFs
    for key in (
        "audit_report_pdf",
        "decision_brief_pdf",
        "technical_monograph_pdf",
        "pitch_deck_pdf",
    ):
        pdf_bytes = artifacts[key].read_bytes()
        assert b"/Author (Gabriel Okundaye)" in pdf_bytes
        assert "\u2014".encode() not in pdf_bytes

    pitch_pdf_bytes = artifacts["pitch_deck_pdf"].read_bytes()
    assert pitch_pdf_bytes.count(b"/Type /Page\n") + pitch_pdf_bytes.count(b"/Type /Page ") <= 13

    # 2. Strictly 12 slides & clean core.xml author in PPTX
    pptx_path = artifacts["pitch_deck_pptx"]
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 12
    assert prs.core_properties.author == "Gabriel Okundaye"
    with zipfile.ZipFile(pptx_path, "r") as zf:
        core_xml = zf.read("docProps/core.xml").decode("utf-8")
        assert "Gabriel Okundaye" in core_xml
        assert "python-pptx" not in core_xml

    # 3. Live Excel formulas & clean core.xml author in XLSX
    xlsx_path = artifacts["financial_workbook_xlsx"]
    wb = load_workbook(str(xlsx_path), data_only=False)
    assert wb.properties.creator == "Gabriel Okundaye"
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
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        core_xml = zf.read("docProps/core.xml").decode("utf-8")
        assert "Gabriel Okundaye" in core_xml
        assert "openpyxl" not in core_xml

    # 4. Offline HTML simulator: Gabriel Okundaye meta, JSON script data, zero .innerHTML
    html_text = artifacts["offline_simulator_html"].read_text(encoding="utf-8")
    assert '<meta name="author" content="Gabriel Okundaye" />' in html_text
    assert 'id="ssot-data"' in html_text
    assert ".innerHTML" not in html_text
    assert "\u2014" not in html_text
