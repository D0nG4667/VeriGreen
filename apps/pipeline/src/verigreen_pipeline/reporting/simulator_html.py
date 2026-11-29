"""Interactive offline HTML/JS simulator aligned 1:1 with z3_gate.py and zero .innerHTML."""

from __future__ import annotations

import html
import json
from pathlib import Path

from verigreen_domain.schemas import QUADRANTS
from verigreen_domain.viz.theme import build_css_root_vars
from verigreen_pipeline.reporting.context import ReportContext


def build_offline_simulator_html(ctx: ReportContext, out_path: Path) -> Path:
    """Compile dashboard/index.html strictly bound to ReportContext and CSS theme tokens."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    safe_author = html.escape(ctx.author, quote=True)
    payload = {
        "author": ctx.author,
        "generated_utc": ctx.generated_utc,
        "total_sovereigns": ctx.total_sovereigns,
        "verified_sovereigns_count": ctx.verified_sovereigns_count,
        "quarantined_sovereigns_count": ctx.quarantined_sovereigns_count,
        "underserved_green_alpha_global_count": ctx.underserved_green_alpha_global_count,
        "underserved_green_alpha_africa_count": ctx.underserved_green_alpha_africa_count,
        "mean_africa_ember_gco2_per_kwh": round(ctx.mean_africa_ember_gco2_per_kwh, 2),
        "mean_africa_findex_account_pct": round(ctx.mean_africa_findex_account_pct, 2),
        "quadrants": [
            {
                "id": q.quadrant_id,
                "label": q.display_label,
                "global": ctx.quadrant_counts_global.get(q.quadrant_id, 0),
                "africa": ctx.quadrant_counts_africa.get(q.quadrant_id, 0),
                "strategy": q.strategy_summary,
            }
            for q in QUADRANTS
        ],
    }
    safe_json = json.dumps(payload, indent=2).replace("</", "<\\/")
    root_vars = build_css_root_vars()

    html_text = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="author" content="{safe_author}" />
  <title>VeriGreen Offline Decision Simulator</title>
  <style>
{root_vars}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Inter", "Segoe UI", Arial, sans-serif;
      background: var(--vg-surface-50);
      color: var(--vg-ink-900);
      line-height: 1.5;
    }}
    header {{
      background: var(--vg-forest-950);
      color: var(--vg-canvas-white);
      padding: 20px 28px;
      border-bottom: 4px solid var(--vg-emerald-500);
    }}
    header h1 {{ margin: 0 0 4px 0; font-size: 22px; }}
    header p {{ margin: 0; color: var(--vg-amber-100); font-size: 13px; }}
    main {{ max-width: 1120px; margin: 24px auto; padding: 0 20px 40px; display: grid; gap: 20px; }}
    .grid-kpi {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; }}
    .card {{
      background: var(--vg-canvas-white);
      border: 1px solid var(--vg-border-200);
      border-radius: 10px;
      padding: 16px 18px;
    }}
    .kpi-label {{ font-size: 12px; color: var(--vg-ink-600); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-value {{ font-size: 26px; font-weight: 700; color: var(--vg-forest-900); margin-top: 4px; }}
    .sim-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    @media (max-width: 820px) {{ .sim-grid {{ grid-template-columns: 1fr; }} }}
    label {{ display: block; font-size: 13px; font-weight: 600; margin-bottom: 10px; }}
    input[type="range"] {{ width: 100%; accent-color: var(--vg-emerald-700); }}
    .status-pill {{
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      background: var(--vg-amber-100);
      color: var(--vg-forest-950);
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 10px; border-bottom: 1px solid var(--vg-border-200); }}
    th {{ color: var(--vg-forest-950); background: var(--vg-surface-50); }}
  </style>
</head>
<body>
  <header>
    <h1>VeriGreen Offline Green Capital Simulator</h1>
    <p>Proof-Verified Climate Working Capital | 10Alytics Global Hackathon 2026 | Authors: {safe_author}</p>
  </header>
  <main>
    <section class="grid-kpi" id="kpi-grid"></section>
    <section class="sim-grid">
      <div class="card">
        <h2>Borrower Covenant and Unit Economics Controls</h2>
        <label>
          Requested Working Capital (USD): <span id="val-principal">8500</span>
          <input id="inp-principal" type="range" min="1500" max="25000" step="500" value="8500" />
        </label>
        <label>
          Verified Monthly MSME Revenue (USD): <span id="val-revenue">5200</span>
          <input id="inp-revenue" type="range" min="1500" max="15000" step="250" value="5200" />
        </label>
        <label>
          Existing Monthly Debt Service (USD): <span id="val-debt">100</span>
          <input id="inp-debt" type="range" min="0" max="2500" step="50" value="100" />
        </label>
        <label>
          Monthly Energy Spend (USD): <span id="val-energy">320</span>
          <input id="inp-energy" type="range" min="50" max="2500" step="25" value="320" />
        </label>
        <label>
          SDG 12 Green Efficiency Score (/100): <span id="val-green">84</span>
          <input id="inp-green" type="range" min="35" max="100" step="1" value="84" />
        </label>
        <label>
          Monthly Diesel Replaced (Liters): <span id="val-diesel">180</span>
          <input id="inp-diesel" type="range" min="0" max="500" step="10" value="180" />
        </label>
      </div>
      <div class="card">
        <h2>Deterministic Z3 Covenant Parity Result</h2>
        <p><span class="status-pill" id="out-status">SAT (APPROVED)</span></p>
        <p><strong>Green APR Discount (10 bps/pt above 55):</strong> <span id="out-discount">290 bps</span></p>
        <p><strong>Effective Loan APR (13.00% Bank Floor):</strong> <span id="out-apr">15.10%</span></p>
        <p><strong>Debt Service Ratio (Max 40%):</strong> <span id="out-dsr">15.5%</span></p>
        <p><strong>Energy Intensity (Max 25%):</strong> <span id="out-energy-pct">6.2%</span></p>
        <p><strong>Monthly CO2e Avoided (2.68 kg/L):</strong> <span id="out-co2">482.4 kg</span></p>
        <p><strong>Violated Covenants:</strong> <span id="out-violated">None</span></p>
      </div>
    </section>
    <section class="card">
      <h2>4-Quadrant Sovereign Verification Summary (SSOT)</h2>
      <table>
        <thead>
          <tr>
            <th>Quadrant</th>
            <th>Global Verified</th>
            <th>Africa Verified</th>
            <th>Allocation Action</th>
          </tr>
        </thead>
        <tbody id="quadrant-tbody"></tbody>
      </table>
    </section>
  </main>
  <script id="ssot-data" type="application/json">{safe_json}</script>
  <script>
    (function () {{
      const raw = document.getElementById("ssot-data").textContent || "{{}}";
      const ssot = JSON.parse(raw);

      const kpiGrid = document.getElementById("kpi-grid");
      const kpis = [
        ["Verified Sovereigns", String(ssot.verified_sovereigns_count)],
        ["Quarantined Outliers", String(ssot.quarantined_sovereigns_count)],
        ["Africa Green Alpha", String(ssot.underserved_green_alpha_africa_count)],
        ["Africa Grid Baseline", ssot.mean_africa_ember_gco2_per_kwh + " gCO2e/kWh"]
      ];
      kpis.forEach(function (pair) {{
        const card = document.createElement("div");
        card.className = "card";
        const lbl = document.createElement("div");
        lbl.className = "kpi-label";
        lbl.textContent = pair[0];
        const val = document.createElement("div");
        val.className = "kpi-value";
        val.textContent = pair[1];
        card.appendChild(lbl);
        card.appendChild(val);
        kpiGrid.appendChild(card);
      }});

      const tbody = document.getElementById("quadrant-tbody");
      (ssot.quadrants || []).forEach(function (q) {{
        const tr = document.createElement("tr");
        [q.label, String(q.global), String(q.africa), q.strategy].forEach(function (cellText) {{
          const td = document.createElement("td");
          td.textContent = cellText;
          tr.appendChild(td);
        }});
        tbody.appendChild(tr);
      }});

      function recompute() {{
        const principal = Number(document.getElementById("inp-principal").value);
        const revenue = Number(document.getElementById("inp-revenue").value);
        const existingDebt = Number(document.getElementById("inp-debt").value);
        const energySpend = Number(document.getElementById("inp-energy").value);
        const green = Number(document.getElementById("inp-green").value);
        const diesel = Number(document.getElementById("inp-diesel").value);

        document.getElementById("val-principal").textContent = String(principal);
        document.getElementById("val-revenue").textContent = String(revenue);
        document.getElementById("val-debt").textContent = String(existingDebt);
        document.getElementById("val-energy").textContent = String(energySpend);
        document.getElementById("val-green").textContent = String(green);
        document.getElementById("val-diesel").textContent = String(diesel);

        const baseBps = 1800;
        const floorBps = 1300;
        const maxAffordable = Math.max(0, baseBps - floorBps);
        const rawDiscount = Math.max(0, Math.floor((green - 55.0) * 10));
        const candidateDiscount = Math.min(450, rawDiscount, maxAffordable);

        const monthlyInstallment = principal / 12.0;
        const dsrRatio = revenue > 0 ? (existingDebt + monthlyInstallment) / revenue : 1.0;
        const energyRatio = revenue > 0 ? energySpend / revenue : 1.0;

        const violated = [];
        if (revenue <= 0 || principal <= 0 || dsrRatio > 0.40) violated.push("RULE_MAX_DSR_40_PCT");
        if (green < 55.0) violated.push("RULE_SDG12_MIN_GREEN_SCORE_55");
        if (energyRatio > 0.25) violated.push("RULE_MAX_ENERGY_INTENSITY_25_PCT");
        if (principal > 3.0 * revenue) violated.push("RULE_MAX_LOAN_3X_MONTHLY_REV");

        const approved = violated.length === 0;
        const appliedDiscount = approved ? candidateDiscount : 0;
        const effectiveBps = baseBps - appliedDiscount;

        document.getElementById("out-status").textContent = approved
          ? "SAT (APPROVED)"
          : "UNSAT (COVENANT BREACH)";
        document.getElementById("out-discount").textContent = appliedDiscount + " bps";
        document.getElementById("out-apr").textContent = (effectiveBps / 100).toFixed(2) + "%";
        document.getElementById("out-dsr").textContent = (dsrRatio * 100).toFixed(1) + "%";
        document.getElementById("out-energy-pct").textContent = (energyRatio * 100).toFixed(1) + "%";
        document.getElementById("out-co2").textContent = (diesel * 2.68).toFixed(1) + " kg";
        document.getElementById("out-violated").textContent = approved ? "None" : violated.join(", ");
      }}

      ["inp-principal", "inp-revenue", "inp-debt", "inp-energy", "inp-green", "inp-diesel"].forEach(function (id) {{
        document.getElementById(id).addEventListener("input", recompute);
      }});
      recompute();
    }})();
  </script>
</body>
</html>
"""
    out_path.write_text(html_text, encoding="utf-8")
    return out_path
