"""Single-command orchestrator compiling SVGs, PDFs, PPTX, XLSX, and offline HTML."""

from __future__ import annotations

from pathlib import Path

from verigreen_pipeline.reporting.charts_png import render_all_pngs
from verigreen_pipeline.reporting.context import ReportContext
from verigreen_pipeline.reporting.deck import build_pitch_deck_pptx
from verigreen_pipeline.reporting.pdf import render_all_pdfs
from verigreen_pipeline.reporting.simulator_html import build_offline_simulator_html
from verigreen_pipeline.reporting.svg import render_all_svgs
from verigreen_pipeline.reporting.workbook import build_financial_workbook


def build_all_deliverables(
    root: Path | None = None,
    *,
    ctx: ReportContext | None = None,
    use_browser: bool = True,
) -> dict[str, Path]:
    """Build all executive deliverables from one ReportContext without duplicated calculations."""
    base = root or Path(__file__).resolve().parents[5]
    report_ctx = ctx or ReportContext.load_default(base)
    reports_dir = base / "reports"
    charts_dir = reports_dir / "charts"
    png_dir = charts_dir / "png"
    dashboard_dir = base / "dashboard"

    chart_paths = render_all_svgs(report_ctx, charts_dir)
    png_paths = render_all_pngs(report_ctx, png_dir)
    pdf_paths = render_all_pdfs(
        report_ctx,
        reports_dir,
        chart_paths,
        use_browser=use_browser,
        brand_dir=base / "apps" / "web" / "public" / "brand",
    )
    pptx_path = build_pitch_deck_pptx(
        report_ctx,
        reports_dir / "VeriGreen_Pitch_Deck.pptx",
        brand_dir=base / "apps" / "web" / "public" / "brand",
        chart_pngs=png_paths,
    )
    xlsx_path = build_financial_workbook(
        report_ctx,
        reports_dir / "VeriGreen_Financial_Impact_Model.xlsx",
    )
    html_path = build_offline_simulator_html(report_ctx, dashboard_dir / "index.html")

    return {
        **chart_paths,
        **png_paths,
        **pdf_paths,
        "pitch_deck_pptx": pptx_path,
        "financial_workbook_xlsx": xlsx_path,
        "offline_simulator_html": html_path,
    }
