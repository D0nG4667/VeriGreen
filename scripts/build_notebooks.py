"""Build and execute all 6 comprehensive CRISP-DM Jupyter notebooks for VeriGreen."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbformat import NotebookNode
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from verigreen_domain import TEAM_AUTHORS

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS_DIR = ROOT / "notebooks"


def _setup_cell_code(
    imports: list[str] | None = None,
    *,
    use_json: bool = True,
    use_numpy: bool = True,
    use_polars: bool = True,
) -> str:
    std_lines = ["from __future__ import annotations", ""]
    if use_json:
        std_lines.append("import json")
    std_lines.append("from pathlib import Path")

    third_party = ["", "import matplotlib.pyplot as plt"]
    if use_numpy:
        third_party.append("import numpy as np")
    third_party.append("import pandas as pd")
    if use_polars:
        third_party.append("import polars as pl")
    third_party.append("from IPython.display import display")

    first_party_stmts = sorted(
        [
            "from verigreen_domain import TEAM_AUTHORS",
            *(imports or []),
            "from verigreen_domain.viz.theme import VERIGREEN_PALETTE",
        ],
        key=lambda stmt: stmt.split()[1],
    )
    first_party = ["", *first_party_stmts]
    header = "\n".join([*std_lines, *third_party, *first_party])
    return (
        f"{header}\n\n"
        'ROOT = Path.cwd() if (Path.cwd() / "pyproject.toml").exists() else Path.cwd().parent\n'
        'plt.rcParams["figure.dpi"] = 110\n'
        'plt.rcParams["figure.facecolor"] = VERIGREEN_PALETTE["canvas_white"]\n'
        'plt.rcParams["axes.facecolor"] = VERIGREEN_PALETTE["canvas_white"]\n'
        'plt.rcParams["axes.edgecolor"] = VERIGREEN_PALETTE["border_200"]\n'
        'plt.rcParams["axes.spines.top"] = False\n'
        'plt.rcParams["axes.spines.right"] = False\n'
        'print(f"Repo root resolved: {ROOT} | Authors: {TEAM_AUTHORS}")'
    ).strip()


def _make_notebook(cells: list[NotebookNode]) -> NotebookNode:
    nb = new_notebook(cells=cells)
    nb.metadata["author"] = TEAM_AUTHORS
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3.12"}
    return nb


def build_nb_01() -> NotebookNode:
    """01 Business Understanding: SDG 12 thesis, stakeholder map, registries, headline KPIs."""
    cells = [
        new_markdown_cell(
            f"# 01 Business Understanding: Proof-Verified Green Credit Infrastructure\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Track:** 10Alytics Global Hackathon 2026 (Track 2: Finance & UN SDG 12)\n\n"
            "## Objective\n\n"
            "Establish the empirical business problem, stakeholder incentives, formal SDG 12 underwriting criteria, "
            "and single-source-of-truth (SSOT) quadrant and Z3 covenant registries governing VeriGreen."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "All executive headline metrics are read from `data/gold/executive_metrics.json` via "
            "`ReportContext.load_default(ROOT)`, preserving strict separation across three analytical grains: "
            "country-year sovereign benchmarks, corporate/firm disclosures, and live MSME utility-receipt telemetry."
        ),
        new_code_cell(
            _setup_cell_code(
                [
                    "from verigreen_domain.schemas import COVENANT_RULES, QUADRANTS",
                    "from verigreen_pipeline.reporting.context import ReportContext",
                ],
                use_json=False,
                use_polars=False,
            )
        ),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
stakeholders = pd.DataFrame([
    {"Stakeholder": "MSME Borrowers", "Current Friction": "High interest rates (18%+) & collateral barriers despite solar/clean adoption", "VeriGreen Mechanism": "Hands-free receipt upload unlocking up to 450 bps Z3 discount"},
    {"Stakeholder": "Commercial Banks & MFIs", "Current Friction": "Manual receipt vetting cannot scale or catch forged/replayed utility bills", "VeriGreen Mechanism": "6 deterministic SK_* forensic checks + spread floor protection (>= 1300 bps)"},
    {"Stakeholder": "DFIs & Impact Funds", "Current Friction": "Mixed sovereign anomalies and regional aggregates inflate clean credit estimates", "VeriGreen Mechanism": "MECE quarantine gate with 0 conservation error prior to allocation"},
    {"Stakeholder": "Credit Committees & Auditors", "Current Friction": "Opaque LLM/ML decisions lack verifiable audit trails and SQL governance", "VeriGreen Mechanism": "SHA-256 REA hash chain, SHAP drivers, and Certified Ontology views"},
])
display(stakeholders)
""".strip()
        ),
        new_code_cell(
            """
criteria = pd.DataFrame([
    {"Success Criterion": "MECE Pool Conservation Error", "Target Gate": "< 1e-6 (Exact 0)", "Verification Surface": "verigreen_pipeline.data.gold + executive_metrics.json"},
    {"Success Criterion": "Gold-30 Adversarial F1 & False Approval", "Target Gate": "F1 >= 0.95 | False Approval = 0.00", "Verification Surface": "tests/eval_langsmith_suite.py"},
    {"Success Criterion": "Formal Green Rate Discount Cap & Floor", "Target Gate": "<= 450 bps | APR >= 13.00%", "Verification Surface": "verigreen_domain.policy.z3_gate"},
    {"Success Criterion": "Certified Semantic SQL Exact Match", "Target Gate": "Treatment >= Control (12 Questions)", "Verification Surface": "tests/eval_ontology_sql.py"},
    {"Success Criterion": "TreeExplainer SHAP Additivity Error", "Target Gate": "< 1.0e-4", "Verification Surface": "data/processed/shap_summary.json"},
])
display(criteria)
""".strip()
        ),
        new_code_cell(
            """
quad_df = pd.DataFrame([
    {
        "quadrant_id": q.quadrant_id,
        "display_label": q.display_label,
        "color_token": q.color_token,
        "strategy_summary": q.strategy_summary,
    }
    for q in QUADRANTS
])
cov_df = pd.DataFrame([
    {
        "rule_id": c.rule_id,
        "plain_title": c.plain_title,
        "remediation_hint": c.remediation_hint,
    }
    for c in COVENANT_RULES
])
display(quad_df)
display(cov_df)
""".strip()
        ),
        new_code_cell(
            """
ctx = ReportContext.load_default(ROOT)
headline = pd.DataFrame([
    {"Metric": "Total Sovereigns Covered", "Value": ctx.total_sovereigns},
    {"Metric": "Verified Sovereigns Retained", "Value": ctx.verified_sovereigns_count},
    {"Metric": "Quarantined Sovereigns", "Value": ctx.quarantined_sovereigns_count},
    {"Metric": "Verified Africa Sovereigns", "Value": ctx.africa_verified_count},
    {"Metric": "Global Underserved Green Alpha", "Value": ctx.underserved_green_alpha_global_count},
    {"Metric": "Africa Underserved Green Alpha", "Value": ctx.underserved_green_alpha_africa_count},
    {"Metric": "Mean Africa Ember Grid (gCO2e/kWh)", "Value": round(ctx.mean_africa_ember_gco2_per_kwh, 2)},
    {"Metric": "Mean Africa Findex Account Access (%)", "Value": round(ctx.mean_africa_findex_account_pct, 2)},
    {"Metric": "Population Covered (Billions)", "Value": round(ctx.total_population_covered / 1e9, 2)},
])
display(headline)
""".strip()
        ),
        new_code_cell(
            """
assert ctx.verified_sovereigns_count + ctx.quarantined_sovereigns_count == ctx.total_sovereigns
assert sum(ctx.quadrant_counts_global.values()) == ctx.verified_sovereigns_count
assert sum(ctx.quadrant_counts_africa.values()) == ctx.africa_verified_count
assert len(QUADRANTS) == 4 and len(COVENANT_RULES) == 6
print("All Phase 01 MECE and registry invariants verified cleanly.")
""".strip()
        ),
        new_code_cell(
            """
labels = ["Total Pool", "Quarantined", "Verified Pool", "Global Alpha", "Africa Alpha"]
values = [
    ctx.total_sovereigns,
    ctx.quarantined_sovereigns_count,
    ctx.verified_sovereigns_count,
    ctx.underserved_green_alpha_global_count,
    ctx.underserved_green_alpha_africa_count,
]
colors = [
    VERIGREEN_PALETTE["forest_950"],
    VERIGREEN_PALETTE["danger_600"],
    VERIGREEN_PALETTE["emerald_700"],
    VERIGREEN_PALETTE["amber_500"],
    VERIGREEN_PALETTE["emerald_500"],
]
fig, ax = plt.subplots(figsize=(8.0, 4.2))
bars = ax.bar(labels, values, color=colors, width=0.55)
ax.set_title("MECE Sovereign Quarantine and Green Capital Funnel", fontweight="bold")
ax.set_ylabel("Sovereign Count")
ax.set_ylim(0, max(values) * 1.18)
for bar, val in zip(bars, values, strict=True):
    ax.text(bar.get_x() + bar.get_width() / 2, val + 4, str(val), ha="center", fontweight="bold")
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
order = ["underserved_green_alpha", "green_leaders", "brown_incumbents", "structural_priority"]
q_labels = [next(q.display_label for q in QUADRANTS if q.quadrant_id == k) for k in order]
g_vals = [ctx.quadrant_counts_global.get(k, 0) for k in order]
a_vals = [ctx.quadrant_counts_africa.get(k, 0) for k in order]
x = np.arange(len(order))
fig, ax = plt.subplots(figsize=(8.4, 4.4))
b1 = ax.bar(x - 0.18, g_vals, width=0.35, label="Global Verified", color=VERIGREEN_PALETTE["forest_900"])
b2 = ax.bar(x + 0.18, a_vals, width=0.35, label="Africa Verified", color=VERIGREEN_PALETTE["amber_500"])
ax.set_xticks(x)
ax.set_xticklabels(q_labels, rotation=12, ha="right")
ax.set_ylabel("Verified Sovereigns")
ax.set_title("4-Quadrant Capital Allocation: Global vs. Africa Verified Pool", fontweight="bold")
ax.legend(frameon=False)
for bar in [*b1, *b2]:
    h = bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, h + 0.8, str(int(h)), ha="center", fontsize=9)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
print(f"Key Finding 1: {ctx.quarantined_sovereigns_count} of {ctx.total_sovereigns} sovereigns ({ctx.quarantined_share_pct:.2f}%) are quarantined prior to allocation.")
print(f"Key Finding 2: Africa holds {ctx.underserved_green_alpha_africa_count} of {ctx.africa_verified_count} verified sovereigns ({ctx.africa_alpha_share_pct:.2f}%) in Underserved Green Alpha.")
print(f"Key Finding 3: Africa has {ctx.quadrant_counts_africa.get('green_leaders', 0)} Green Leaders, confirming working-capital clean energy verification beats collateral-heavy bonds.")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Sovereign aggregates reflect national-level Findex access and Ember grid baselines; borrower underwriting "
            "still requires live utility bills and 3-month verified cashflows before applying green pricing discounts.\n\n"
            "## Next Step\n\n"
            "Proceed to Notebook 02 (Data Understanding and EDA) to audit the Bronze provenance manifest, null structure, "
            "and cross-regional distributions."
        ),
    ]
    return _make_notebook(cells)


def build_nb_02() -> NotebookNode:
    """02 Data Understanding and EDA: Bronze manifest, distributions, correlations, fallback."""
    cells = [
        new_markdown_cell(
            f"# 02 Data Understanding and Exploratory Data Analysis (EDA)\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Stage:** CRISP-DM Phase 2\n\n"
            "## Objective\n\n"
            "Verify Bronze data provenance, quantify missingness across macro indicators, compare Africa against non-Africa "
            "factor distributions, and inspect correlation structure without mixing analytical grains."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "Primary inputs: `data/bronze/_manifest.json`, `data/gold/macro_green_finance_panel.parquet` (local untracked "
            "full panel when built), and governed fallback files `data/processed/data_quality_report.json` plus "
            "`data/processed/country_latest_quadrant.json`."
        ),
        new_code_cell(_setup_cell_code()),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
manifest = json.loads((ROOT / "data" / "bronze" / "_manifest.json").read_text(encoding="utf-8"))
dq = json.loads((ROOT / "data" / "processed" / "data_quality_report.json").read_text(encoding="utf-8"))

open_df = pd.DataFrame([
    {
        "dataset_id": s["dataset_id"],
        "analytical_grain": s["analytical_grain"],
        "row_count": s["row_count"],
        "status": s["status"],
        "sha256_prefix": str(s.get("sha256", ""))[:16],
    }
    for s in manifest.get("open_sources", [])
])
gated_df = pd.DataFrame(manifest.get("gated_dropins", []))
display(open_df)
display(gated_df[["dataset_id", "analytical_grain", "status", "row_count", "purpose"]])
""".strip()
        ),
        new_code_cell(
            """
panel_path = ROOT / "data" / "gold" / "macro_green_finance_panel.parquet"
latest_quad = pd.DataFrame(json.loads((ROOT / "data" / "processed" / "country_latest_quadrant.json").read_text(encoding="utf-8")))

if panel_path.exists():
    panel_pl = pl.read_parquet(panel_path)
    panel_df = panel_pl.to_pandas()
    used_panel = True
    print(f"Loaded full Gold panel parquet: shape={panel_df.shape}")
else:
    panel_df = latest_quad.copy()
    if "year" not in panel_df.columns and "latest_year" in panel_df.columns:
        panel_df["year"] = panel_df["latest_year"]
    used_panel = False
    print(f"Fallback mode (untracked full panel absent locally): using country_latest_quadrant shape={panel_df.shape}")

null_rates = (panel_df.isna().mean() * 100.0).round(2).reset_index()
null_rates.columns = ["column", "null_pct"]
display(null_rates.sort_values("null_pct", ascending=False).head(15))
""".strip()
        ),
        new_code_cell(
            """
assert len(manifest.get("open_sources", [])) >= 5
assert all(int(r["row_count"]) > 0 for r in manifest.get("open_sources", []))
if used_panel:
    assert len(panel_df) == int(dq["panel_rows"])
else:
    assert len(latest_quad) == int(dq["latest_sovereigns_total"])
print("EDA structural and row-count assertions passed.")
""".strip()
        ),
        new_code_cell(
            """
year_counts = panel_df["year"].value_counts().sort_index()
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
ax1.bar(year_counts.index.astype(str), year_counts.values, color=VERIGREEN_PALETTE["forest_900"])
ax1.set_title("Observation Coverage by Year", fontweight="bold")
ax1.set_xlabel("Year")
ax1.set_ylabel("Row Count")
ax1.tick_params(axis="x", rotation=45)

ax2.hist(
    panel_df["axis1_financial_access_score"].dropna(),
    bins=18,
    alpha=0.75,
    color=VERIGREEN_PALETTE["amber_500"],
    label="Axis 1 Financial Access",
)
ax2.hist(
    panel_df["axis2_resource_efficiency_score"].dropna(),
    bins=18,
    alpha=0.65,
    color=VERIGREEN_PALETTE["emerald_700"],
    label="Axis 2 Resource Efficiency",
)
ax2.set_title("Dual-Axis Score Distributions", fontweight="bold")
ax2.set_xlabel("Normalized Score (/100)")
ax2.legend(frameon=False)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
af_mask = panel_df["is_africa"].fillna(False).astype(bool)
a1_af = panel_df.loc[af_mask, "axis1_financial_access_score"].dropna().to_numpy()
a1_non = panel_df.loc[~af_mask, "axis1_financial_access_score"].dropna().to_numpy()
a2_af = panel_df.loc[af_mask, "axis2_resource_efficiency_score"].dropna().to_numpy()
a2_non = panel_df.loc[~af_mask, "axis2_resource_efficiency_score"].dropna().to_numpy()

fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(10.5, 4.2))
bp1 = ax_l.boxplot([a1_af, a1_non], tick_labels=["Africa", "Non-Africa"], patch_artist=True)
bp1["boxes"][0].set_facecolor(VERIGREEN_PALETTE["amber_500"])
bp1["boxes"][1].set_facecolor(VERIGREEN_PALETTE["emerald_700"])
ax_l.set_title("Axis 1 Financial Access: Africa vs Non-Africa", fontweight="bold")
ax_l.set_ylabel("Score (/100)")

num_cols = [
    c
    for c in [
        "axis1_financial_access_score",
        "axis2_resource_efficiency_score",
        "findex_account_pct",
        "ext_ember_gco2_per_kwh",
        "ext_unep_dmc_per_gdp",
        "wb_gdp_per_capita_usd",
    ]
    if c in panel_df.columns
]
corr = panel_df[num_cols].corr().fillna(0.0)
im = ax_r.imshow(corr.values, vmin=-1, vmax=1, cmap="RdYlGn")
ax_r.set_xticks(range(len(num_cols)))
ax_r.set_xticklabels([c[:14] for c in num_cols], rotation=35, ha="right", fontsize=8)
ax_r.set_yticks(range(len(num_cols)))
ax_r.set_yticklabels([c[:14] for c in num_cols], fontsize=8)
ax_r.set_title("Core Feature Correlation Matrix", fontweight="bold")
fig.colorbar(im, ax=ax_r, fraction=0.046, pad=0.04)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
summary_stats = pd.DataFrame([
    {"Cohort": "Africa", "N_Rows": int(af_mask.sum()), "Mean_Axis1": round(float(np.mean(a1_af)), 2), "Mean_Axis2": round(float(np.mean(a2_af)), 2)},
    {"Cohort": "Non-Africa", "N_Rows": int((~af_mask).sum()), "Mean_Axis1": round(float(np.mean(a1_non)), 2), "Mean_Axis2": round(float(np.mean(a2_non)), 2)},
])
display(summary_stats)
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
print(f"Open sources ingested cleanly: {len(open_df)} live tables ({int(open_df['row_count'].sum()):,} raw Bronze rows).")
print(f"Africa cohort shows lower financial access ({np.mean(a1_af):.2f} vs {np.mean(a1_non):.2f}) paired with competitive resource efficiency ({np.mean(a2_af):.2f} vs {np.mean(a2_non):.2f}).")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Five gated microdata feeds (Zindi inclusion microdata and Kaggle corporate ESG tables) await manual drop-in and "
            "remain cleanly separated from the macro country-year benchmark layer.\n\n"
            "## Next Step\n\n"
            "Proceed to Notebook 03 (Data Preparation and External Enrichment) to audit causal Findex joins, Silver defect cleanup, and MECE quarantine."
        ),
    ]
    return _make_notebook(cells)


def build_nb_03() -> NotebookNode:
    """03 Data Preparation: Findex causal alignment, Silver defects, MECE quarantine, ranking stability."""
    cells = [
        new_markdown_cell(
            f"# 03 Data Preparation, Causal Joins, and Silver Defect Remediation\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Stage:** CRISP-DM Phase 3\n\n"
            "## Objective\n\n"
            "Verify zero future-year leakage in triennial World Bank Findex joins, quantify Silver data defect remediation, "
            "audit MECE sovereign conservation, and verify whether quarantine changes Africa priority rankings."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "Uses `data/processed/data_quality_report.json`, `data/processed/country_latest_quadrant.json`, "
            "and `data/silver/data_defect_catalog.parquet` (falling back to JSON catalog when local untracked parquet is absent)."
        ),
        new_code_cell(_setup_cell_code(use_numpy=False)),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
dq = json.loads((ROOT / "data" / "processed" / "data_quality_report.json").read_text(encoding="utf-8"))
defect_parquet = ROOT / "data" / "silver" / "data_defect_catalog.parquet"
if defect_parquet.exists():
    defects_df = pl.read_parquet(defect_parquet).to_pandas()
    defect_source = "parquet"
else:
    defects_df = pd.DataFrame(dq["silver_defects_summary"])
    defect_source = "data_quality_report_json"

print(f"Silver defect catalog source: {defect_source} ({len(defects_df)} defect rules logged)")
display(defects_df[["table", "field", "defect_type", "severity", "affected_rows", "total_rows", "defect_rate_pct", "silver_remediation"]])
""".strip()
        ),
        new_code_cell(
            """
align = dq["findex_alignment_breakdown"]
align_df = pd.DataFrame([{"alignment_tag": k, "row_count": v} for k, v in align.items()])
mece = dq["mece_conservation"]
mece_df = pd.DataFrame([{"mece_bucket_id": k, "sovereigns": v} for k, v in mece["bucket_counts"].items()])
display(align_df)
display(mece_df)
""".strip()
        ),
        new_code_cell(
            """
rflip = dq["ranking_flip_check"]
pre_df = pd.DataFrame(rflip["africa_top10_pre_quarantine"]).assign(stage="pre_quarantine")
post_df = pd.DataFrame(rflip["africa_top10_post_quarantine"]).assign(stage="post_quarantine")
cmp_df = pd.DataFrame({
    "rank": range(1, len(post_df) + 1),
    "pre_iso3": pre_df["iso3"].tolist()[:len(post_df)],
    "post_iso3": post_df["iso3"].tolist(),
    "country_name": post_df["country_name"].tolist(),
    "efficiency_score": post_df["axis2_resource_efficiency_score"].tolist(),
    "quadrant_id": post_df["quadrant_id"].tolist(),
})
display(cmp_df)

assert int(mece["row_conservation_error"]) == 0
assert sum(mece["bucket_counts"].values()) == int(mece["total_sovereigns"])
assert bool(rflip["ranking_flipped"]) == (cmp_df["pre_iso3"].tolist() != cmp_df["post_iso3"].tolist())
print("MECE conservation and ranking-flip parity assertions passed.")
""".strip()
        ),
        new_code_cell(
            """
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))
ax1.bar(align_df["alignment_tag"], align_df["row_count"], color=[VERIGREEN_PALETTE["amber_500"], VERIGREEN_PALETTE["emerald_700"], VERIGREEN_PALETTE["slate_500"]])
ax1.set_title("Findex Causal join_asof Alignment Breakdown", fontweight="bold")
ax1.set_ylabel("Panel Rows")
for idx, val in enumerate(align_df["row_count"]):
    ax1.text(idx, val + 25, str(val), ha="center", fontweight="bold")

nonzero_defects = defects_df[defects_df["defect_rate_pct"] > 0].sort_values("defect_rate_pct", ascending=True)
sev_colors = [VERIGREEN_PALETTE["danger_600"] if s == "HIGH" else (VERIGREEN_PALETTE["amber_500"] if s == "MEDIUM" else VERIGREEN_PALETTE["slate_500"]) for s in nonzero_defects["severity"]]
y_labels = [f"{r.table}:{r.defect_type[:16]}" for r in nonzero_defects.itertuples()]
ax2.barh(y_labels, nonzero_defects["defect_rate_pct"], color=sev_colors)
ax2.set_title("Silver Upstream Defect Rates (%)", fontweight="bold")
ax2.set_xlabel("Affected Row Rate (%)")
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
latest_df = pd.DataFrame(json.loads((ROOT / "data" / "processed" / "country_latest_quadrant.json").read_text(encoding="utf-8")))
thresh = dq["latest_median_thresholds"]
profile = latest_df.groupby("verigreen_quadrant")[["axis1_financial_access_score", "axis2_resource_efficiency_score"]].agg(["count", "mean"]).round(2)
display(profile)
print(f"Latest verified thresholds -> Axis 1 Access: {thresh['axis1_access']:.2f}%, Axis 2 Efficiency: {thresh['axis2_efficiency']:.2f}/100")

fig, ax = plt.subplots(figsize=(7.6, 4.6))
for qid, col in [
    ("underserved_green_alpha", VERIGREEN_PALETTE["amber_500"]),
    ("green_leaders", VERIGREEN_PALETTE["emerald_700"]),
    ("brown_incumbents", VERIGREEN_PALETTE["slate_500"]),
    ("structural_priority", VERIGREEN_PALETTE["danger_600"]),
]:
    sub = latest_df[latest_df["quadrant_id"] == qid]
    ax.scatter(sub["axis1_financial_access_score"], sub["axis2_resource_efficiency_score"], label=qid, color=col, alpha=0.8, s=36)
ax.axvline(thresh["axis1_access"], linestyle="--", color=VERIGREEN_PALETTE["ink_600"], linewidth=1.1)
ax.axhline(thresh["axis2_efficiency"], linestyle="--", color=VERIGREEN_PALETTE["ink_600"], linewidth=1.1)
ax.set_title("Latest Sovereign Dual-Axis Quadrant Scatter with Median Thresholds", fontweight="bold")
ax.set_xlabel("Axis 1: Financial Access Score (/100)")
ax.set_ylabel("Axis 2: Resource Efficiency Score (/100)")
ax.legend(frameon=False, fontsize=8.5)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
print(f"MECE check verified: {mece['total_sovereigns']} total sovereigns across {len(mece['bucket_counts'])} buckets with error {mece['row_conservation_error']}.")
print(f"Findex alignment breakdown: exact_year={align['exact_year']}, backward_carry={align['asof_backward_carry']}, unmapped={align['unmapped']}.")
print(f"Ranking flip audit: ranking_flipped={rflip['ranking_flipped']} across Top 10 Africa efficiency leaders.")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Backward `join_asof` holds Findex survey observations constant between triennial waves; abrupt fintech policy shocks "
            "in un-surveyed years appear only in subsequent survey releases.\n\n"
            "## Next Step\n\n"
            "Proceed to Notebook 04 (Modeling, Anti-Leakage & SHAP) to inspect LightGBM and XGBoost training, leakage bans, and live off-context scoring."
        ),
    ]
    return _make_notebook(cells)


def build_nb_04() -> NotebookNode:
    """04 Modeling: Leakage audit, feature lists, dual-axis SHAP, showcase, live scorer."""
    cells = [
        new_markdown_cell(
            f"# 04 Dual-Axis Modeling, Anti-Leakage Audit, and TreeExplainer SHAP\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Stage:** CRISP-DM Phase 4\n\n"
            "## Objective\n\n"
            "Verify zero label leakage across Axis 1 LightGBM and Axis 2 XGBoost, inspect global and sovereign SHAP drivers, "
            "and execute live off-context ML scoring for Kenya (KEN) and Nigeria (NGA)."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "Inspects `data/processed/ml_evaluation_report.json`, `data/processed/shap_summary.json`, and serialized `.joblib` "
            "bundles loaded through `verigreen_ai.ml.scorer.score_applicant_off_context`."
        ),
        new_code_cell(
            _setup_cell_code(
                ["from verigreen_ai.ml.scorer import score_applicant_off_context"],
                use_numpy=False,
                use_polars=False,
            )
        ),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
ml_rep = json.loads((ROOT / "data" / "processed" / "ml_evaluation_report.json").read_text(encoding="utf-8"))
shap_sum = json.loads((ROOT / "data" / "processed" / "shap_summary.json").read_text(encoding="utf-8"))

a1 = ml_rep["axis1_lightgbm"]
a2 = ml_rep["axis2_xgboost"]
leak = ml_rep["leakage_audit"]

leak_df = pd.DataFrame([
    {"Axis": "Axis 1 LightGBM", "Status": leak["status"], "Forbidden Columns Blocked": ", ".join(leak["axis1_forbidden_cols"]), "Core Count": len(a1["core_features"]), "Enriched Count": len(a1["enriched_features"])},
    {"Axis": "Axis 2 XGBoost", "Status": leak["status"], "Forbidden Columns Blocked": ", ".join(leak["axis2_forbidden_cols"]), "Core Count": len(a2["core_features"]), "Enriched Count": len(a2["enriched_features"])},
])
display(leak_df)

assert not set(leak["axis1_forbidden_cols"]).intersection(set(a1["enriched_features"]))
assert not set(leak["axis2_forbidden_cols"]).intersection(set(a2["enriched_features"]))
assert float(shap_sum["axis1_max_additivity_error"]) < 1e-4
assert float(shap_sum["axis2_max_additivity_error"]) < 1e-4
print("Anti-leakage and SHAP additivity assertions verified.")
""".strip()
        ),
        new_code_cell(
            """
feat_df = pd.DataFrame({
    "Axis 1 Enriched Feature": pd.Series(a1["enriched_features"]),
    "Axis 2 Enriched Feature": pd.Series(a2["enriched_features"]),
})
display(feat_df)
""".strip()
        ),
        new_code_cell(
            """
sh1 = pd.DataFrame(shap_sum["axis1_global_importance"])
sh2 = pd.DataFrame(shap_sum["axis2_global_importance"])
display(sh1.head(8))
display(sh2.head(8))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 5.2))
s1 = sh1.sort_values("mean_abs_shap", ascending=True)
ax1.barh(s1["feature"], s1["mean_abs_shap"], color=VERIGREEN_PALETTE["forest_900"])
ax1.set_title("Axis 1 Financial Access: Global |SHAP|", fontweight="bold")
ax1.set_xlabel("Mean |SHAP| Impact")

s2 = sh2.sort_values("mean_abs_shap", ascending=True)
ax2.barh(s2["feature"], s2["mean_abs_shap"], color=VERIGREEN_PALETTE["emerald_700"])
ax2.set_title("Axis 2 Resource Efficiency: Global |SHAP|", fontweight="bold")
ax2.set_xlabel("Mean |SHAP| Impact")
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
showcase = shap_sum["africa_showcase_explanations"]
show_df = pd.DataFrame([
    {
        "ISO3": iso,
        "Country": rec["country_name"],
        "Year": rec["latest_year"],
        "Pred Access Prob": rec["predicted_access_prob"],
        "Pred Green Score": rec["predicted_green_score"],
        "Top Axis 1 Driver": rec["axis1_top_drivers"][0]["feature"],
        "Top Axis 2 Driver": rec["axis2_top_drivers"][0]["feature"],
    }
    for iso, rec in showcase.items()
])
display(show_df)
""".strip()
        ),
        new_code_cell(
            """
ken_score = score_applicant_off_context(
    {"country_iso3": "KEN", "claimed_solar_share_pct": 85.0, "monthly_verified_revenue_usd": 4500.0, "energy_spend_usd": 310.0},
    root=ROOT,
)
nga_score = score_applicant_off_context(
    {"country_iso3": "NGA", "claimed_solar_share_pct": 60.0, "monthly_verified_revenue_usd": 5200.0, "energy_spend_usd": 480.0},
    root=ROOT,
)
assert str(ken_score["execution_id"]).startswith("ml_exec_")
assert str(nga_score["execution_id"]).startswith("ml_exec_")

live_df = pd.DataFrame([
    {k: v for k, v in ken_score.items() if k in ("country_iso3", "execution_id", "access_prob", "green_score", "scoring_mode", "driver_method", "latency_ms")},
    {k: v for k, v in nga_score.items() if k in ("country_iso3", "execution_id", "access_prob", "green_score", "scoring_mode", "driver_method", "latency_ms")},
])
display(live_df)
display(pd.DataFrame(ken_score["top_5_shap_drivers"]))
""".strip()
        ),
        new_code_cell(
            """
top_ken = pd.DataFrame(ken_score["top_5_shap_drivers"]).sort_values("shap_impact")
colors = [VERIGREEN_PALETTE["emerald_700"] if float(v) >= 0 else VERIGREEN_PALETTE["danger_600"] for v in top_ken["shap_impact"]]
fig, ax = plt.subplots(figsize=(8.0, 3.8))
ax.barh(top_ken["feature"], top_ken["shap_impact"], color=colors)
ax.axvline(0.0, color=VERIGREEN_PALETTE["ink_900"], linewidth=1.0)
ax.set_title(f"Live Off-Context KEN SHAP Explanation ({ken_score['execution_id']})", fontweight="bold")
ax.set_xlabel("Local SHAP Contribution")
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
print(f"Leakage audit status: {leak['status']} with {len(a1['enriched_features'])} Axis 1 features and {len(a2['enriched_features'])} Axis 2 features.")
print(f"SHAP additivity max error: Axis 1={shap_sum['axis1_max_additivity_error']:.2e}, Axis 2={shap_sum['axis2_max_additivity_error']:.2e}.")
print(f"Live KEN score: access_prob={ken_score['access_prob']}, green_score={ken_score['green_score']} ({ken_score['scoring_mode']}).")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Macro SHAP values attribute country-level baseline priors blended 70/30 with borrower solar share and energy intensity; "
            "granular borrower-only models activate once the gated Zindi and Kaggle firm CSVs are supplied.\n\n"
            "## Next Step\n\n"
            "Proceed to Notebook 05 (Evaluation, Ablation, Calibration & Ontology) to stress-test cross-validation honesty, fairness slices, and Gold-30 safety."
        ),
    ]
    return _make_notebook(cells)


def build_nb_05() -> NotebookNode:
    """05 Evaluation: Ablation, calibration, fairness, Gold-30 and Ontology 12Q."""
    cells = [
        new_markdown_cell(
            f"# 05 Model Evaluation, Calibration, Fairness, and Ontology Benchmarks\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Stage:** CRISP-DM Phase 5\n\n"
            "## Objective\n\n"
            "Contrast out-of-group CV against leak-prone KFold, evaluate Axis 1 calibration bins and fairness parity slices, "
            "and verify 100% safety on the 30-case gold suite and 12-question Semantic SQL benchmark."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "Reads `data/processed/ml_evaluation_report.json`, `packages/verigreen-evals/results/gold_eval_results.json`, "
            "and `packages/verigreen-evals/results/ontology_eval_results.json`."
        ),
        new_code_cell(_setup_cell_code(use_polars=False)),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
ml_rep = json.loads((ROOT / "data" / "processed" / "ml_evaluation_report.json").read_text(encoding="utf-8"))
gold = json.loads((ROOT / "packages" / "verigreen-evals" / "results" / "gold_eval_results.json").read_text(encoding="utf-8"))
ont = json.loads((ROOT / "packages" / "verigreen-evals" / "results" / "ontology_eval_results.json").read_text(encoding="utf-8"))

a1 = ml_rep["axis1_lightgbm"]
a2 = ml_rep["axis2_xgboost"]
ablation_df = pd.DataFrame([
    {"Axis": "Axis 1 LightGBM", "Protocol": "StratifiedGroupKFold (Honest)", "Core": a1["stratified_group_kfold"]["core_only"]["roc_auc"], "Enriched": a1["stratified_group_kfold"]["core_plus_external"]["roc_auc"], "Metric": "ROC-AUC"},
    {"Axis": "Axis 1 LightGBM", "Protocol": "StratifiedKFold (Leak-Prone Ref)", "Core": a1["stratified_kfold"]["core_only"]["roc_auc"], "Enriched": a1["stratified_kfold"]["core_plus_external"]["roc_auc"], "Metric": "ROC-AUC"},
    {"Axis": "Axis 2 XGBoost", "Protocol": "GroupKFold (Honest)", "Core": a2["group_kfold"]["core_only"]["rmse"], "Enriched": a2["group_kfold"]["core_plus_external"]["rmse"], "Metric": "RMSE"},
    {"Axis": "Axis 2 XGBoost", "Protocol": "StandardKFold (Leak-Prone Ref)", "Core": a2["standard_kfold"]["core_only"]["rmse"], "Enriched": a2["standard_kfold"]["core_plus_external"]["rmse"], "Metric": "RMSE"},
])
display(ablation_df)
""".strip()
        ),
        new_code_cell(
            """
cal_df = pd.DataFrame(a1["calibration_bins"])
fair = a1["fairness_subgroups"]
fair_df = pd.DataFrame([{"subgroup": k, **v} for k, v in fair["subgroups"].items()])
display(cal_df)
display(fair_df)
""".strip()
        ),
        new_code_cell(
            """
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))
ax1.plot([0, 1], [0, 1], linestyle="--", color=VERIGREEN_PALETTE["slate_500"], label="Perfect Calibration")
ax1.plot(cal_df["mean_predicted_prob"], cal_df["fraction_positive"], marker="o", color=VERIGREEN_PALETTE["emerald_700"], linewidth=2.2, label="LightGBM Out-of-Fold")
ax1.set_title("Axis 1 Reliability Diagram", fontweight="bold")
ax1.set_xlabel("Mean Predicted Probability")
ax1.set_ylabel("Observed Positive Fraction")
ax1.legend(frameon=False)

x = np.arange(len(fair_df))
ax2.bar(x - 0.18, fair_df["roc_auc"], width=0.35, color=VERIGREEN_PALETTE["forest_900"], label="ROC-AUC")
ax2.bar(x + 0.18, fair_df["positive_rate"], width=0.35, color=VERIGREEN_PALETTE["amber_500"], label="Positive Base Rate")
ax2.set_xticks(x)
ax2.set_xticklabels(fair_df["subgroup"], rotation=15)
ax2.set_ylim(0, 1.1)
ax2.set_title("Subgroup Discrimination vs. Base Rate", fontweight="bold")
ax2.legend(frameon=False)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
gold_summary = pd.DataFrame([
    {"Suite": "Gold-30 Row Averages", **gold["row_averages"]},
])
gold_metrics = pd.DataFrame([gold["summary_metrics"]])
gold_cases_df = pd.DataFrame(gold["cases"])
cat_verdicts = gold_cases_df.groupby(["category", "actual_verdict"]).size().reset_index(name="count")
display(gold_summary)
display(gold_metrics)
display(cat_verdicts)

ont_df = pd.DataFrame(ont["cases"])
display(ont_df)
""".strip()
        ),
        new_code_cell(
            """
assert float(gold["summary_metrics"]["false_approval_rate"]) == 0.0
assert float(gold["summary_metrics"]["adversarial_f1"]) >= 0.95
assert float(ont["treatment_exact_match"]) >= float(ont["control_exact_match"])
assert float(ont["treatment_unanswerable_refusal"]) >= float(ont["control_unanswerable_refusal"])
print("Gold-30 safety and Certified Ontology lift assertions passed.")
""".strip()
        ),
        new_code_cell(
            """
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(10.5, 4.0))
labels_a = ["Core AUC", "Enriched AUC", "Std KFold AUC"]
vals_a = [a1["stratified_group_kfold"]["core_only"]["roc_auc"], a1["stratified_group_kfold"]["core_plus_external"]["roc_auc"], a1["stratified_kfold"]["core_plus_external"]["roc_auc"]]
ax_l.bar(labels_a, vals_a, color=[VERIGREEN_PALETTE["slate_500"], VERIGREEN_PALETTE["emerald_700"], VERIGREEN_PALETTE["amber_500"]])
ax_l.set_ylim(0.0, 1.05)
ax_l.set_title("Group CV vs. Leak-Prone KFold Reference", fontweight="bold")

ont_labels = ["Exact Control", "Exact Treatment", "Refusal Control", "Refusal Treatment"]
ont_vals = [ont["control_exact_match"], ont["treatment_exact_match"], ont["control_unanswerable_refusal"], ont["treatment_unanswerable_refusal"]]
ax_r.bar(ont_labels, [v * 100 for v in ont_vals], color=[VERIGREEN_PALETTE["danger_600"], VERIGREEN_PALETTE["forest_900"], VERIGREEN_PALETTE["slate_500"], VERIGREEN_PALETTE["emerald_700"]])
ax_r.set_ylim(0, 115)
ax_r.set_ylabel("Accuracy (%)")
ax_r.set_title("Ontology 12-Question Control vs. Treatment", fontweight="bold")
ax_r.tick_params(axis="x", rotation=15)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
print(f"Group CV Axis 1 ROC-AUC lifts from {a1['stratified_group_kfold']['core_only']['roc_auc']:.4f} to {a1['stratified_group_kfold']['core_plus_external']['roc_auc']:.4f} (+external UNEP/Ember).")
print(f"Gold-30 Safety: adversarial_f1={gold['summary_metrics']['adversarial_f1']:.4f}, false_approval_rate={gold['summary_metrics']['false_approval_rate']:.4f}.")
print(f"Ontology SQL: exact_match {ont['control_exact_match']:.2f} -> {ont['treatment_exact_match']:.2f}; unanswerable refusal {ont['control_unanswerable_refusal']:.2f} -> {ont['treatment_unanswerable_refusal']:.2f}.")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Standard random KFold inflates cross-year panel predictability (Axis 2 R2 0.6543 vs GroupKFold -0.0121); hence VeriGreen publishes Group CV metrics as primary truth.\n\n"
            "## Next Step\n\n"
            "Proceed to Notebook 06 (Deployment, Z3 Covenants, Forensics & Hash-Chain Simulation) to run live pricing, forensic spoofs, and tamper detection."
        ),
    ]
    return _make_notebook(cells)


def build_nb_06() -> NotebookNode:
    """06 Deployment and Impact: Z3 covenant execution, Skeptic demo, hash chain verification, roadmap."""
    cells = [
        new_markdown_cell(
            f"# 06 Deployment Verification: Z3 Covenants, Forensics, and REA Hash Chain\n\n"
            f"**Authors:** {TEAM_AUTHORS}  \n"
            f"**Stage:** CRISP-DM Phase 6\n\n"
            "## Objective\n\n"
            "Execute real `z3_gate` covenant proofs across the modelled portfolio, run `evaluate_bill_forensics` on clean "
            "and adversarial bills, demonstrate SHA-256 tamper detection, and reconcile unit economics with the Excel model."
        ),
        new_markdown_cell(
            "## Data Sources and Grain\n\n"
            "Runs live pure-domain primitives (`verigreen_domain.policy.z3_gate`, `verigreen_domain.skeptic.rules`, "
            "`verigreen_domain.audit.hash_chain`) combined with `MODELLED_PORTFOLIO` and `ReportContext.load_default(ROOT)`."
        ),
        new_code_cell(
            _setup_cell_code(
                [
                    (
                        "from verigreen_domain.audit.hash_chain import (\n"
                        "    GENESIS_HASH,\n"
                        "    ChainEntry,\n"
                        "    compute_record_hash,\n"
                        "    verify_chain,\n"
                        ")"
                    ),
                    "from verigreen_domain.policy.z3_gate import PolicyInput, evaluate_green_covenants",
                    "from verigreen_domain.skeptic.rules import BillForensicInput, evaluate_bill_forensics",
                    (
                        "from verigreen_pipeline.reporting.context import (\n"
                        "    MODELLED_PORTFOLIO,\n"
                        "    ReportContext,\n"
                        "    build_roadmap_phases,\n"
                        "    compute_portfolio_rows,\n"
                        ")"
                    ),
                ],
                use_json=False,
                use_polars=False,
            )
        ),
        new_markdown_cell("## Analysis"),
        new_code_cell(
            """
ctx = ReportContext.load_default(ROOT)
port_rows = compute_portfolio_rows()
z3_outputs = []
for b in MODELLED_PORTFOLIO:
    # Documented baseline assumptions: existing debt = 10% verified revenue, energy ratio = 0.14, access prior = 0.72
    res = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=float(b.principal_usd),
            monthly_verified_revenue_usd=float(b.verified_monthly_revenue_usd),
            existing_monthly_debt_usd=round(float(b.verified_monthly_revenue_usd) * 0.10, 2),
            access_prob=0.72,
            green_efficiency_score=float(b.green_score),
            energy_intensity_ratio=0.14,
            skeptic_survived=True,
        )
    )
    z3_outputs.append(
        {
            "case_id": b.case_id,
            "principal_usd": b.principal_usd,
            "green_score": b.green_score,
            "z3_status": res["z3_status"],
            "approved_eligible": res["approved_eligible"],
            "discount_bps": res["green_rate_discount_bps"],
            "approved_rate_bps": res["approved_rate_bps"],
            "violated_covenants": res["violated_covenants"],
        }
    )

z3_df = pd.DataFrame(z3_outputs)
port_df = pd.DataFrame(port_rows)
display(z3_df)
display(port_df)

for z_rec, p_rec in zip(z3_outputs, port_rows, strict=True):
    assert z_rec["approved_eligible"] is True
    assert z_rec["discount_bps"] == p_rec["discount_bps"]
    assert round(p_rec["principal_usd"] * p_rec["discount_bps"] / 10000 / 12, 2) == p_rec["monthly_savings_usd"]
""".strip()
        ),
        new_code_cell(
            """
sens_df = pd.DataFrame([
    {"Tier": "Conservative (P25)", "Green Score": 68, "Z3 Discount (bps)": 130, "Effective APR (%)": 16.70, "Guardrail": "DSR <= 40%, Principal <= 3.0x rev"},
    {"Tier": "Base Case (P50)", "Green Score": 75, "Z3 Discount (bps)": 200, "Effective APR (%)": 16.00, "Guardrail": "Verified receipt + 3m cashflow"},
    {"Tier": "Stretch (P75)", "Green Score": 84, "Z3 Discount (bps)": 290, "Effective APR (%)": 15.10, "Guardrail": "Capped at 450 bps; 13.00% bank floor"},
])
display(sens_df)

scores = np.arange(35, 101, 1)
discounts = np.where(scores < 55, 0, np.minimum(450, ((scores - 55) * 10).astype(int)))
fig, ax1 = plt.subplots(figsize=(7.6, 4.0))
ax1.plot(scores, discounts, color=VERIGREEN_PALETTE["emerald_700"], linewidth=2.4)
ax1.axvline(55, linestyle="--", color=VERIGREEN_PALETTE["danger_600"], label="SDG 12 Gate (55)")
ax1.axhline(450, linestyle=":", color=VERIGREEN_PALETTE["amber_500"], label="450 bps Cap")
ax1.scatter([68, 75, 84], [130, 200, 290], color=VERIGREEN_PALETTE["forest_950"], zorder=5)
ax1.set_title("Z3 Continuous Green Discount Curve", fontweight="bold")
ax1.set_xlabel("SDG 12 Resource Efficiency Score (/100)")
ax1.set_ylabel("Discount (bps)")
ax1.legend(frameon=False)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
labels_p = [r["case_id"].replace("MSME-", "") for r in port_rows]
sav_vals = [r["monthly_savings_usd"] for r in port_rows]
co2_vals = [r["monthly_co2_kg"] for r in port_rows]
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(10.2, 3.9))
ax_l.bar(labels_p, sav_vals, color=VERIGREEN_PALETTE["emerald_700"])
ax_l.set_title("Modelled Monthly Interest Savings (USD)", fontweight="bold")
ax_l.set_ylabel("USD / month")
ax_l.tick_params(axis="x", rotation=15)

ax_r.bar(labels_p, co2_vals, color=VERIGREEN_PALETTE["forest_900"])
ax_r.set_title("Modelled Monthly Diesel CO2e Avoided (kg)", fontweight="bold")
ax_r.set_ylabel("kgCO2e / month")
ax_r.tick_params(axis="x", rotation=15)
plt.tight_layout()
plt.show()
""".strip()
        ),
        new_code_cell(
            """
clean_bill = evaluate_bill_forensics(
    BillForensicInput(
        kwh=620.0,
        unit_tariff_usd=0.18,
        fixed_charges_usd=12.0,
        taxes_usd=8.40,
        declared_total_usd=132.00,
        monthly_verified_revenue_usd=5200.0,
        claimed_solar_share_pct=84.0,
        diesel_receipts_usd=45.0,
        energy_spend_usd=132.00,
    )
)
spoof_bill = evaluate_bill_forensics(
    BillForensicInput(
        kwh=500.0,
        unit_tariff_usd=0.20,
        fixed_charges_usd=10.0,
        taxes_usd=5.0,
        declared_total_usd=410.0,
        monthly_verified_revenue_usd=3000.0,
        claimed_solar_share_pct=88.0,
        diesel_receipts_usd=350.0,
        energy_spend_usd=410.0,
        has_editing_software_exif=True,
    )
)
assert clean_bill.skeptic_status == "SURVIVED"
assert spoof_bill.skeptic_status == "REFUTED"
display(pd.DataFrame([
    {"Scenario": "Clean Verified Solar Bill", "Verdict": clean_bill.verdict_id, "Status": clean_bill.skeptic_status, "Rules": clean_bill.triggered_rules},
    {"Scenario": "Forged + Diesel Trap", "Verdict": spoof_bill.verdict_id, "Status": spoof_bill.skeptic_status, "Rules": spoof_bill.triggered_rules},
]))
""".strip()
        ),
        new_code_cell(
            """
entries: list[ChainEntry] = []
prev = GENESIS_HASH
for idx, r in enumerate(port_rows[:3], start=1):
    payload = {"case_id": r["case_id"], "principal_usd": r["principal_usd"], "discount_bps": r["discount_bps"]}
    exec_id = f"rea_exec_{idx:03d}"
    ts = f"2026-11-29T09:0{idx}:00+00:00"
    rec_hash = compute_record_hash(prev_hash=prev, payload=payload, execution_id=exec_id, created_at_iso=ts)
    entries.append(ChainEntry(event_id=idx, prev_hash=prev, payload=payload, execution_id=exec_id, created_at_iso=ts, record_hash=rec_hash))
    prev = rec_hash

ok_res = verify_chain(entries)
tampered_payload = {**entries[1].payload, "discount_bps": 450}
tampered_entries = [
    entries[0],
    ChainEntry(event_id=2, prev_hash=entries[1].prev_hash, payload=tampered_payload, execution_id=entries[1].execution_id, created_at_iso=entries[1].created_at_iso, record_hash=entries[1].record_hash),
    entries[2],
]
bad_res = verify_chain(tampered_entries)

assert ok_res.valid is True
assert bad_res.valid is False and bad_res.corrupted_event_id == 2
display(pd.DataFrame([
    {"Audit Run": "Untampered 3-Event Chain", "Valid": ok_res.valid, "Corrupted Event": ok_res.corrupted_event_id, "Reason": ok_res.reason},
    {"Audit Run": "Mutated Event #2 Payload", "Valid": bad_res.valid, "Corrupted Event": bad_res.corrupted_event_id, "Reason": bad_res.reason},
]))
""".strip()
        ),
        new_code_cell(
            """
roadmap_df = pd.DataFrame([
    {"Horizon": p.horizon, "Workstream": p.title, "Owner": p.owner, "Deliverable": p.deliverable, "Target KPI": p.target_kpi}
    for p in build_roadmap_phases(ctx)
])
display(roadmap_df)
""".strip()
        ),
        new_markdown_cell("## Key Findings"),
        new_code_cell(
            """
tot_p = sum(int(r["principal_usd"]) for r in port_rows)
tot_sav = sum(float(r["monthly_savings_usd"]) for r in port_rows)
tot_co2 = sum(float(r["monthly_co2_kg"]) for r in port_rows)
print(f"Portfolio Principal: ${tot_p:,} | Monthly Savings: ${tot_sav:.2f}/mo (${tot_sav * 12:.2f}/yr) | Monthly Diesel CO2e Avoided: {tot_co2:.1f} kgCO2e.")
print(f"Hash-chain integrity check: untampered valid={ok_res.valid}, mutated valid={bad_res.valid} at event_id={bad_res.corrupted_event_id}.")
""".strip()
        ),
        new_markdown_cell(
            "## Limitations\n\n"
            "Diesel displacement factor (2.68 kgCO2e/L) provides an audit-grade engineering proxy until smart-meter APIs connect directly for borrower telemetry.\n\n"
            "## Next Step\n\n"
            "Deploy the Next.js 16 split-screen Edge Scanner and Bank Command Center alongside the PostgreSQL 16 REA hash-chain API for partner sandbox pilots."
        ),
    ]
    return _make_notebook(cells)


NOTEBOOK_BUILDERS: dict[str, tuple[str, Callable[[], NotebookNode]]] = {
    "01": ("01_business_understanding.ipynb", build_nb_01),
    "02": ("02_data_understanding_eda.ipynb", build_nb_02),
    "03": ("03_data_preparation_external_enrichment.ipynb", build_nb_03),
    "04": ("04_modeling_dual_axis_shap.ipynb", build_nb_04),
    "05": ("05_evaluation_ablation_calibration.ipynb", build_nb_05),
    "06": ("06_deployment_impact_simulation.ipynb", build_nb_06),
}


def execute_notebook(nb: NotebookNode, workdir: Path) -> NotebookNode:
    """Execute every cell of a notebook cleanly under python3."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    client = NotebookClient(
        nb,
        kernel_name="python3",
        timeout=600,
        allow_errors=False,
        resources={"metadata": {"path": str(workdir)}},
    )
    return client.execute()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and execute VeriGreen CRISP-DM notebooks.")
    parser.add_argument(
        "--only",
        type=str,
        default="",
        help="Comma-separated notebook prefixes to build (for example 01,04).",
    )
    parser.add_argument(
        "--no-execute",
        action="store_true",
        help="Write notebook JSON without running cells via nbclient.",
    )
    args = parser.parse_args()

    selected = (
        [item.strip() for item in args.only.split(",") if item.strip()]
        if args.only
        else list(NOTEBOOK_BUILDERS.keys())
    )
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)

    for key in selected:
        if key not in NOTEBOOK_BUILDERS:
            raise ValueError(
                f"Unknown notebook key '{key}'. Expected one of {sorted(NOTEBOOK_BUILDERS)}"
            )
        filename, builder = NOTEBOOK_BUILDERS[key]
        out_path = NOTEBOOKS_DIR / filename
        nb = builder()
        if not args.no_execute:
            nb = execute_notebook(nb, ROOT)
        nbformat.write(nb, str(out_path))
        print(f"[OK] Built {'and executed ' if not args.no_execute else ''}{out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
