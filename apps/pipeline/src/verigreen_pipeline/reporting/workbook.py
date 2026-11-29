"""Dynamic Excel workbook compiler with live Excel formulas and team author metadata."""

from __future__ import annotations

import zipfile
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from verigreen_domain.schemas import QUADRANTS, TEAM_AUTHORS
from verigreen_domain.viz.theme import palette_hex_bare
from verigreen_pipeline.reporting.context import (
    DIESEL_KG_CO2E_PER_LITER,
    MODELLED_PORTFOLIO,
    ReportContext,
)


def _fill(token: str) -> PatternFill:
    color = palette_hex_bare(token)
    return PatternFill(start_color=color, end_color=color, fill_type="solid")


def _font(*, bold: bool = False, size: int = 11, token: str = "ink_900") -> Font:
    return Font(name="Calibri", size=size, bold=bold, color=palette_hex_bare(token))


def _style_header(ws: object, row: int, headers: tuple[str, ...]) -> None:
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col_idx, value=text)  # type: ignore[attr-defined]
        cell.fill = _fill("forest_950")
        cell.font = _font(bold=True, size=11, token="canvas_white")
        cell.alignment = Alignment(horizontal="left", vertical="center")


def sanitize_ooxml_author(package_path: Path, author: str = TEAM_AUTHORS) -> None:
    """Rewrite docProps/core.xml and strip third-party tool signatures inside XLSX/PPTX."""
    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    safe_author = xml_escape(author)
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:creator>{safe_author}</dc:creator>"
        f"<cp:lastModifiedBy>{safe_author}</cp:lastModifiedBy>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:modified>'
        "</cp:coreProperties>"
    ).encode()

    tmp_path = package_path.with_suffix(f"{package_path.suffix}.tmp")
    with (
        zipfile.ZipFile(package_path, "r") as src,
        zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as dst,
    ):
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "docProps/core.xml":
                dst.writestr(info.filename, core_xml)
            elif info.filename == "docProps/app.xml":
                root = ET.fromstring(data)
                for elem in root.iter():
                    if elem.tag.endswith("Application") and elem.text:
                        elem.text = "VeriGreen Deliverables Compiler"
                dst.writestr(
                    info.filename, ET.tostring(root, encoding="utf-8", xml_declaration=True)
                )
            else:
                dst.writestr(info.filename, data)
    tmp_path.replace(package_path)


def build_financial_workbook(ctx: ReportContext, out_path: Path) -> Path:
    """Compile the multi-tab VeriGreen Excel workbook with live cross-sheet formulas."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    now_utc = datetime.now(UTC).replace(tzinfo=None)
    wb.properties.creator = ctx.author
    wb.properties.lastModifiedBy = ctx.author
    wb.properties.created = now_utc
    wb.properties.modified = now_utc
    wb.properties.title = "VeriGreen Financial Impact and Sovereign Quarantine Model"

    ws_exec = wb.active
    assert ws_exec is not None
    ws_exec.title = "Executive_Summary"
    ws_mece = wb.create_sheet("MECE_Quarantine")
    ws_unit = wb.create_sheet("Unit_Economics")
    ws_ml = wb.create_sheet("ML_and_Ontology")

    # Sheet 2 first so Executive_Summary links via exact dynamic row coordinates
    ws_mece.cell(
        row=1, column=1, value="MECE Sovereign Quarantine and 4-Quadrant Reconciliation"
    ).font = _font(bold=True, size=14, token="forest_950")
    mece_rows: dict[str, int] = {}
    row = 4
    _style_header(ws_mece, row, ("Pool Segment", "Count", "Share of Total"))

    row += 1
    mece_rows["total"] = row
    ws_mece.cell(row=row, column=1, value="Total Sovereign Pool")
    ws_mece.cell(row=row, column=2, value=ctx.total_sovereigns)
    ws_mece.cell(row=row, column=3, value=f"=IFERROR(B{row}/B{mece_rows['total']},0)")

    row += 1
    mece_rows["verified"] = row
    ws_mece.cell(row=row, column=1, value="Verified Sovereigns")
    ws_mece.cell(row=row, column=2, value=ctx.verified_sovereigns_count)
    ws_mece.cell(row=row, column=3, value=f"=IFERROR(B{row}/B{mece_rows['total']},0)")

    row += 1
    mece_rows["quarantined"] = row
    ws_mece.cell(row=row, column=1, value="Quarantined Sovereigns")
    ws_mece.cell(row=row, column=2, value=ctx.quarantined_sovereigns_count)
    ws_mece.cell(row=row, column=3, value=f"=IFERROR(B{row}/B{mece_rows['total']},0)")

    row += 2
    q_header_row = row
    _style_header(
        ws_mece, q_header_row, ("Quadrant ID", "Display Name", "Global Verified", "Africa Verified")
    )
    q_start = q_header_row + 1
    for q in QUADRANTS:
        row += 1
        ws_mece.cell(row=row, column=1, value=q.quadrant_id)
        ws_mece.cell(row=row, column=2, value=q.display_label)
        ws_mece.cell(row=row, column=3, value=ctx.quadrant_counts_global.get(q.quadrant_id, 0))
        ws_mece.cell(row=row, column=4, value=ctx.quadrant_counts_africa.get(q.quadrant_id, 0))
    q_end = row
    row += 1
    ws_mece.cell(row=row, column=1, value="Total Verified Sum").font = _font(bold=True)
    ws_mece.cell(row=row, column=2, value="MECE Check").font = _font(bold=True)
    ws_mece.cell(row=row, column=3, value=f"=SUM(C{q_start}:C{q_end})").font = _font(bold=True)
    ws_mece.cell(row=row, column=4, value=f"=SUM(D{q_start}:D{q_end})").font = _font(bold=True)

    # Sheet 3: Unit_Economics aligned 1:1 with z3_gate.py continuous discount & DSR rules
    ws_unit.cell(
        row=1, column=1, value="VeriGreen MSME Underwriting and Carbon Unit Economics"
    ).font = _font(bold=True, size=14, token="forest_950")
    row = 4
    _style_header(
        ws_unit,
        row,
        (
            "Case ID",
            "Loan Principal (USD)",
            "Verified Monthly Rev (USD)",
            "Green Score (/100)",
            "Z3 Discount (bps)",
            "Monthly Savings (USD)",
            "Monthly CO2 Avoided (kg)",
        ),
    )
    sample_cases = [
        (
            b.case_id,
            b.principal_usd,
            b.verified_monthly_revenue_usd,
            b.green_score,
            b.diesel_liters_displaced,
        )
        for b in MODELLED_PORTFOLIO
    ]
    diesel_factor = DIESEL_KG_CO2E_PER_LITER
    u_start = row + 1
    for case_id, principal, rev, score, liters in sample_cases:
        row += 1
        ws_unit.cell(row=row, column=1, value=case_id)
        ws_unit.cell(row=row, column=2, value=principal)
        ws_unit.cell(row=row, column=3, value=rev)
        ws_unit.cell(row=row, column=4, value=score)
        ws_unit.cell(
            row=row,
            column=5,
            value=f"=IF(D{row}<55,0,MIN(450,INT((D{row}-55)*10)))",
        )
        ws_unit.cell(row=row, column=6, value=f"=ROUND(B{row}*(E{row}/10000)/12,2)")
        ws_unit.cell(row=row, column=7, value=round(liters * diesel_factor, 2))
    u_end = row

    row += 2
    ws_unit.cell(row=row, column=1, value="Portfolio Summary Metric").font = _font(
        bold=True, token="forest_950"
    )
    ws_unit.cell(row=row, column=2, value="Formula Output").font = _font(
        bold=True, token="forest_950"
    )

    row += 1
    port_principal_row = row
    ws_unit.cell(row=port_principal_row, column=1, value="Total Simulated Principal (USD)")
    ws_unit.cell(row=port_principal_row, column=2, value=f"=SUM(B{u_start}:B{u_end})")

    row += 1
    weighted_disc_row = row
    ws_unit.cell(row=weighted_disc_row, column=1, value="Principal-Weighted Green Discount (bps)")
    ws_unit.cell(
        row=weighted_disc_row,
        column=2,
        value=f"=IFERROR(SUMPRODUCT(B{u_start}:B{u_end},E{u_start}:E{u_end})/SUM(B{u_start}:B{u_end}),0)",
    )

    row += 1
    ws_unit.cell(row=row, column=1, value="Total Monthly Interest Savings (USD)")
    ws_unit.cell(row=row, column=2, value=f"=SUM(F{u_start}:F{u_end})")

    row += 1
    ws_unit.cell(row=row, column=1, value="Total Monthly Carbon Avoided (kgCO2e)")
    ws_unit.cell(row=row, column=2, value=f"=SUM(G{u_start}:G{u_end})")

    # Sheet 1: Executive Summary linked strictly via dynamic row map
    ws_exec.cell(
        row=1, column=1, value="VeriGreen Proof-Verified Green Credit Financial Model"
    ).font = _font(bold=True, size=14, token="forest_950")
    ws_exec.cell(
        row=2, column=1, value=f"Authors: {ctx.author} | UTC Snapshot: {ctx.generated_utc}"
    ).font = _font(size=10, token="ink_600")
    row = 4
    _style_header(ws_exec, row, ("Metric", "Value", "Source / Formula Basis"))
    exec_rows: list[tuple[str, object, str]] = [
        (
            "Total Sovereign Records",
            f"=MECE_Quarantine!B{mece_rows['total']}",
            "Linked to MECE Sovereign Pool",
        ),
        (
            "Verified Sovereigns",
            f"=MECE_Quarantine!B{mece_rows['verified']}",
            "Post-quarantine eligible + review pool",
        ),
        (
            "Quarantined Sovereigns",
            f"=MECE_Quarantine!B{mece_rows['quarantined']}",
            "Explicit anomaly and outlier bucket",
        ),
        (
            "MECE Conservation Error",
            f"=IFERROR(ABS(MECE_Quarantine!B{mece_rows['verified']}+MECE_Quarantine!B{mece_rows['quarantined']}-MECE_Quarantine!B{mece_rows['total']}),0)",
            "Exact zero expected",
        ),
        (
            "Global Underserved Green Alpha",
            ctx.underserved_green_alpha_global_count,
            "Priority proof-verified credit bucket",
        ),
        (
            "Africa Underserved Green Alpha",
            ctx.underserved_green_alpha_africa_count,
            "Verified African MSME target sovereigns",
        ),
        (
            "Mean Africa Grid Intensity (gCO2e/kWh)",
            round(ctx.mean_africa_ember_gco2_per_kwh, 2),
            "Ember Electricity SSOT",
        ),
        (
            "Mean Africa Financial Account Access (%)",
            round(ctx.mean_africa_findex_account_pct, 2),
            "World Bank Global Findex 2025",
        ),
        (
            "Simulated Portfolio Principal (USD)",
            f"=Unit_Economics!B{port_principal_row}",
            "Live sum from borrower facility table",
        ),
        (
            "Weighted Avg Green Discount (bps)",
            f"=Unit_Economics!B{weighted_disc_row}",
            "Live SUMPRODUCT discount yield",
        ),
    ]
    for label, value, note in exec_rows:
        row += 1
        ws_exec.cell(row=row, column=1, value=label)
        c_val = ws_exec.cell(row=row, column=2, value=value)
        c_val.font = _font(bold=True, token="forest_900")
        ws_exec.cell(row=row, column=3, value=note)

    # Sheet 4: ML_and_Ontology
    ws_ml.cell(
        row=1, column=1, value="Dual-Axis ML Ablation, SHAP Additivity, and Ontology Lift"
    ).font = _font(bold=True, size=14, token="forest_950")
    row = 4
    _style_header(
        ws_ml,
        row,
        ("Evaluation Check", "Baseline / Control", "VeriGreen Enriched / Treatment", "Lift"),
    )
    eval_rows = [
        (
            "Axis 1 Financial Access ROC-AUC (StratifiedGroupKFold)",
            round(ctx.axis1_core_roc_auc, 4),
            round(ctx.axis1_enriched_roc_auc, 4),
        ),
        (
            "Axis 2 Resource Efficiency RMSE (GroupKFold)",
            round(ctx.axis2_core_rmse, 4),
            round(ctx.axis2_enriched_rmse, 4),
        ),
        (
            "Certified Ontology 12Q SQL Exact Match",
            round(ctx.ontology_control_exact, 4),
            round(ctx.ontology_treatment_exact, 4),
        ),
        (
            "Certified Ontology Unanswerable Refusal Rate",
            round(ctx.ontology_control_refusal, 4),
            round(ctx.ontology_treatment_refusal, 4),
        ),
    ]
    for metric_name, base_v, enr_v in eval_rows:
        row += 1
        ws_ml.cell(row=row, column=1, value=metric_name)
        ws_ml.cell(row=row, column=2, value=base_v)
        ws_ml.cell(row=row, column=3, value=enr_v)
        ws_ml.cell(row=row, column=4, value=f"=C{row}-B{row}")

    # Sheet 5: Africa_Top10
    ws_africa = wb.create_sheet("Africa_Top10")
    ws_africa.cell(
        row=1,
        column=1,
        value="Africa Post-Quarantine Top 10 Resource-Efficient Verified Sovereigns",
    ).font = _font(bold=True, size=14, token="forest_950")
    _style_header(ws_africa, 4, ("Rank", "ISO-3", "Country", "Efficiency Score (/100)", "Quadrant"))
    for idx, top_row in enumerate(ctx.africa_top10_post_quarantine, start=1):
        r_idx = 4 + idx
        ws_africa.cell(row=r_idx, column=1, value=idx)
        ws_africa.cell(row=r_idx, column=2, value=str(top_row.get("iso3", "")))
        ws_africa.cell(row=r_idx, column=3, value=str(top_row.get("country_name", "")))
        ws_africa.cell(
            row=r_idx,
            column=4,
            value=round(float(top_row.get("axis2_resource_efficiency_score", 0.0)), 2),
        )
        ws_africa.cell(
            row=r_idx,
            column=5,
            value=ctx.quadrant_label(str(top_row.get("quadrant_id", ""))),
        )

    # Sheet 6: Data_Defects
    ws_defects = wb.create_sheet("Data_Defects")
    ws_defects.cell(
        row=1, column=1, value="Silver Medallion Data Defect & Remediation Catalog"
    ).font = _font(bold=True, size=14, token="forest_950")
    _style_header(
        ws_defects,
        4,
        (
            "Table",
            "Field",
            "Defect Type",
            "Severity",
            "Affected Rows",
            "Total Rows",
            "Defect Rate (%)",
            "Silver Remediation",
        ),
    )
    for d_idx, defect in enumerate(ctx.silver_defects_summary, start=1):
        r_idx = 4 + d_idx
        ws_defects.cell(row=r_idx, column=1, value=str(defect.get("table", "")))
        ws_defects.cell(row=r_idx, column=2, value=str(defect.get("field", "")))
        ws_defects.cell(row=r_idx, column=3, value=str(defect.get("defect_type", "")))
        ws_defects.cell(row=r_idx, column=4, value=str(defect.get("severity", "")))
        ws_defects.cell(row=r_idx, column=5, value=int(defect.get("affected_rows", 0)))
        ws_defects.cell(row=r_idx, column=6, value=int(defect.get("total_rows", 0)))
        ws_defects.cell(
            row=r_idx,
            column=7,
            value=f"=IFERROR(ROUND(100*E{r_idx}/F{r_idx},2),0)",
        )
        ws_defects.cell(row=r_idx, column=8, value=str(defect.get("silver_remediation", "")))

    for sheet in wb.worksheets:
        for col in sheet.columns:
            col_idx = col[0].column
            max_len = max([len(str(cell.value or "")) for cell in col] + [12])
            sheet.column_dimensions[get_column_letter(col_idx)].width = min(46, max_len + 4)

    wb.save(str(out_path))
    sanitize_ooxml_author(out_path, author=ctx.author)
    return out_path
