"""Typed SSOT registries and schema assertions for VeriGreen."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

TEAM_AUTHORS = "Gabriel Okundaye, David Somenu, Nurudeen Akosile"


@dataclass(frozen=True)
class QuadrantSpec:
    """Typed specification for each 4-Quadrant Green Capital classification."""

    quadrant_id: str
    display_label: str
    color_token: str
    strategy_summary: str


@dataclass(frozen=True)
class MeceBucketSpec:
    """Typed specification for mutually exclusive, collectively exhaustive quarantine buckets."""

    bucket_id: str
    display_label: str
    is_eligible: bool
    color_token: str


@dataclass(frozen=True)
class CovenantRuleSpec:
    """Typed Z3 covenant rule specification."""

    rule_id: str
    plain_title: str
    remediation_hint: str


QUADRANTS: tuple[QuadrantSpec, ...] = (
    QuadrantSpec(
        quadrant_id="underserved_green_alpha",
        display_label="Underserved Green Alpha",
        color_token="amber_500",
        strategy_summary="High resource efficiency, low formal financial access: priority proof-verified green working capital.",
    ),
    QuadrantSpec(
        quadrant_id="green_leaders",
        display_label="Green Leaders",
        color_token="emerald_700",
        strategy_summary="High efficiency and high financial access: benchmark green bond and Scope 3 supply-chain scale.",
    ),
    QuadrantSpec(
        quadrant_id="brown_incumbents",
        display_label="Brown Incumbents",
        color_token="slate_500",
        strategy_summary="High financial access, low resource efficiency: sustainability-linked step-up repricing target.",
    ),
    QuadrantSpec(
        quadrant_id="structural_priority",
        display_label="Structural Priority",
        color_token="danger_600",
        strategy_summary="Low access and low efficiency: DFI blended concessional finance and clean-equipment lease target.",
    ),
)

QUADRANT_BY_ID: dict[str, QuadrantSpec] = {q.quadrant_id: q for q in QUADRANTS}

MECE_BUCKETS: tuple[MeceBucketSpec, ...] = (
    MeceBucketSpec(
        bucket_id="quarantined_incomplete_or_outlier",
        display_label="Quarantined (Incomplete or Outlier)",
        is_eligible=False,
        color_token="danger_600",
    ),
    MeceBucketSpec(
        bucket_id="eligible_underserved_green_alpha",
        display_label="Eligible: Underserved Green Alpha",
        is_eligible=True,
        color_token="amber_500",
    ),
    MeceBucketSpec(
        bucket_id="eligible_green_leaders",
        display_label="Eligible: Green Leaders",
        is_eligible=True,
        color_token="emerald_700",
    ),
    MeceBucketSpec(
        bucket_id="eligible_brown_incumbents",
        display_label="Eligible: Brown Incumbents",
        is_eligible=False,
        color_token="slate_500",
    ),
    MeceBucketSpec(
        bucket_id="eligible_structural_priority",
        display_label="Eligible: Structural Priority",
        is_eligible=False,
        color_token="ink_600",
    ),
)

COVENANT_RULES: tuple[CovenantRuleSpec, ...] = (
    CovenantRuleSpec(
        rule_id="RULE_SKEPTIC_PROOF_SURVIVED",
        plain_title="Adversarial Skeptic Proof Verification",
        remediation_hint="Submit original unaltered utility bill and consistent energy receipts.",
    ),
    CovenantRuleSpec(
        rule_id="RULE_MAX_DSR_40_PCT",
        plain_title="Debt Service Ratio <= 40% of Verified Monthly Revenue",
        remediation_hint="Reduce requested loan principal or extend tenure so monthly debt service stays at or below 40% of verified revenue.",
    ),
    CovenantRuleSpec(
        rule_id="RULE_SDG12_MIN_GREEN_SCORE_55",
        plain_title="SDG 12 Resource-Efficiency Score >= 55/100",
        remediation_hint="Document verified clean-energy or material-efficiency shift to reach at least 55/100.",
    ),
    CovenantRuleSpec(
        rule_id="RULE_MAX_ENERGY_INTENSITY_25_PCT",
        plain_title="Energy Spend <= 25% of Verified Revenue",
        remediation_hint="Verify lower diesel/grid expenditure or higher verified turnover so energy intensity stays at or below 25%.",
    ),
    CovenantRuleSpec(
        rule_id="RULE_MAX_LOAN_3X_MONTHLY_REV",
        plain_title="Requested Principal <= 3.0x Verified Monthly Revenue",
        remediation_hint="Cap requested working-capital facility at 3.0x verified monthly revenue.",
    ),
    CovenantRuleSpec(
        rule_id="RULE_MIN_BANK_SPREAD_FLOOR",
        plain_title="Approved Rate >= Bank Cost of Funds + Minimum Spread",
        remediation_hint="Ensure base rate minus green discount preserves bank cost of funds plus minimum spread.",
    ),
)

COVENANT_BY_ID: dict[str, CovenantRuleSpec] = {c.rule_id: c for c in COVENANT_RULES}

REQUIRED_TIER_ARTIFACTS: Mapping[str, tuple[str, ...]] = {
    "micro": ("utility_bill", "cashflow_3m"),
    "sme": ("utility_bill", "cashflow_3m"),
    "corporate": ("utility_bill", "cashflow_3m", "esg_disclosure"),
}

ML_FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "findex_account_pct": "Formal Financial Account Ownership (% Adults)",
    "imf_fas_branches_per_100k": "Bank Branches per 100k Adults (IMF FAS)",
    "imf_fas_atms_per_100k": "ATMs per 100k Adults (IMF FAS)",
    "wb_private_credit_pct_gdp": "Domestic Private Credit (% of GDP)",
    "wb_gdp_per_capita_usd": "GDP per Capita (USD)",
    "population": "National Population",
    "is_africa": "Africa Sovereign Indicator",
    "year": "Observation Year",
    "wb_electricity_access_pct": "Population with Electricity Access (%)",
    "wb_clean_cooking_pct": "Clean Cooking Access (%)",
    "wb_renewable_energy_pct": "Renewable Final Energy Share (%)",
    "ext_unep_dmc_per_gdp": "Material Consumption per GDP (UNEP SDG 12.2.2)",
    "ext_unep_dmc_per_capita": "Material Consumption per Capita (Tonnes, UNEP)",
    "ext_ember_gco2_per_kwh": "Grid Carbon Intensity (gCO2e/kWh, Ember)",
    "ext_ember_renewables_share_pct": "Grid Renewables Share (%, Ember)",
    "lag1_efficiency_score": "Prior-Year Grid Efficiency Score (Ember t-1)",
    "lag1_efficiency_delta_1y": "Prior-Year Grid Efficiency Momentum (1Y Change)",
    "lag1_efficiency_delta_2y": "Prior-Year Grid Efficiency Trend (2Y Change)",
    "lag1_ember_renewables_share_pct": "Prior-Year Grid Renewables Share (%, Ember t-1)",
    "lag1_gap_years": "Years Since Prior Grid Observation",
}


def validate_required_columns(
    actual_columns: Iterable[str],
    required_columns: Sequence[str],
    table_name: str,
) -> None:
    """Raise ValueError when a table is missing any required schema column."""
    present = set(actual_columns)
    missing = [col for col in required_columns if col not in present]
    if missing:
        raise ValueError(f"{table_name} missing required columns: {', '.join(missing)}")
