"""Feature registries, leakage guards, and human-readable labels for VeriGreen dual-axis ML."""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet

AXIS1_CORE_FEATURES: tuple[str, ...] = (
    "imf_fas_branches_per_100k",
    "imf_fas_atms_per_100k",
    "wb_private_credit_pct_gdp",
    "wb_gdp_per_capita_usd",
    "population",
    "is_africa",
    "year",
)

AXIS1_EXTERNAL_FEATURES: tuple[str, ...] = (
    "wb_electricity_access_pct",
    "wb_clean_cooking_pct",
    "wb_renewable_energy_pct",
    "ext_unep_dmc_per_gdp",
    "ext_unep_dmc_per_capita",
    "ext_ember_gco2_per_kwh",
    "ext_ember_renewables_share_pct",
)

AXIS1_ALL_FEATURES: tuple[str, ...] = AXIS1_CORE_FEATURES + AXIS1_EXTERNAL_FEATURES

AXIS1_FORBIDDEN_LEAKAGE_COLS: frozenset[str] = frozenset(
    {
        "findex_account_pct",
        "findex_female_account_pct",
        "source_baseline_findex_account_pct",
        "axis1_financial_access_score",
        "quadrant_id",
        "verigreen_quadrant",
        "mece_bucket_id",
        "has_complete_dual_axis_evidence",
    }
)

AXIS2_CORE_FEATURES: tuple[str, ...] = (
    "findex_account_pct",
    "imf_fas_branches_per_100k",
    "imf_fas_atms_per_100k",
    "wb_private_credit_pct_gdp",
    "wb_gdp_per_capita_usd",
    "population",
    "is_africa",
    "year",
)

AXIS2_EXTERNAL_FEATURES: tuple[str, ...] = (
    "wb_electricity_access_pct",
    "wb_clean_cooking_pct",
    "ext_unep_dmc_per_gdp",
    "ext_unep_dmc_per_capita",
)

AXIS2_ALL_FEATURES: tuple[str, ...] = AXIS2_CORE_FEATURES + AXIS2_EXTERNAL_FEATURES

AXIS2_FORBIDDEN_LEAKAGE_COLS: frozenset[str] = frozenset(
    {
        "ext_ember_gco2_per_kwh",
        "ext_ember_renewables_share_pct",
        "wb_renewable_energy_pct",
        "axis2_resource_efficiency_score",
        "quadrant_id",
        "verigreen_quadrant",
        "mece_bucket_id",
        "has_complete_dual_axis_evidence",
    }
)

FEATURE_DISPLAY_NAMES: dict[str, str] = {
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
}


def assert_no_target_leakage(
    feature_cols: Sequence[str],
    forbidden_cols: AbstractSet[str],
    axis_name: str,
) -> None:
    """Raise ValueError if any target-derived or forbidden column appears in feature_cols."""
    leaked = sorted(set(feature_cols).intersection(forbidden_cols))
    if leaked:
        raise ValueError(f"Target leakage detected in {axis_name}: {leaked}")
