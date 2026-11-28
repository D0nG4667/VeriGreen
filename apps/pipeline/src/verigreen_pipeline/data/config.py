"""Canonical dataset URLs, ISO-3 sovereign crosswalks, and gated drop-in contracts."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class OpenCsvSource:
    """Allowlisted open HTTPS CSV source specification."""

    dataset_id: str
    url: str
    bronze_filename: str
    sample_filename: str
    analytical_grain: str
    projected_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class WbIndicatorSpec:
    """World Bank API v2 indicator contract."""

    indicator_code: str
    column_name: str
    source_family: str


@dataclass(frozen=True)
class GatedDropinSpec:
    """Manual Track 2 dataset drop-in specification (never fabricated)."""

    dataset_id: str
    bronze_filename: str
    analytical_grain: str
    purpose: str


OPEN_CSV_SOURCES: tuple[OpenCsvSource, ...] = (
    OpenCsvSource(
        dataset_id="unep_dmc_gdp",
        url="https://ourworldindata.org/grapher/domestic-material-consumption-per-unit-of-gdp.csv?v=1&csvType=full&useColumnShortNames=true",
        bronze_filename="unep_dmc_per_gdp.csv",
        sample_filename="sample_unep_dmc_per_gdp.parquet",
        analytical_grain="country_year",
    ),
    OpenCsvSource(
        dataset_id="unep_dmc_cap",
        url="https://ourworldindata.org/grapher/domestic-material-consumption-per-capita.csv?v=1&csvType=full&useColumnShortNames=true",
        bronze_filename="unep_dmc_per_capita.csv",
        sample_filename="sample_unep_dmc_per_capita.parquet",
        analytical_grain="country_year",
    ),
    OpenCsvSource(
        dataset_id="ember_ci",
        url="https://ourworldindata.org/grapher/carbon-intensity-electricity.csv?v=1&csvType=full&useColumnShortNames=true",
        bronze_filename="ember_carbon_intensity.csv",
        sample_filename="sample_ember_carbon_intensity.parquet",
        analytical_grain="country_year",
    ),
    OpenCsvSource(
        dataset_id="ember_yr",
        url="https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
        bronze_filename="ember_yearly_electricity.csv",
        sample_filename="sample_ember_yearly_electricity.parquet",
        analytical_grain="country_year",
        projected_columns=(
            "country",
            "year",
            "iso_code",
            "population",
            "gdp",
            "carbon_intensity_elec",
            "renewables_share_elec",
            "solar_share_elec",
            "wind_share_elec",
            "fossil_share_elec",
            "electricity_generation",
        ),
    ),
)

WB_INDICATOR_SPECS: tuple[WbIndicatorSpec, ...] = (
    WbIndicatorSpec("FX.OWN.TOTL.ZS", "findex_account_pct", "World Bank Global Findex"),
    WbIndicatorSpec("FX.OWN.TOTL.FE.ZS", "findex_female_account_pct", "World Bank Global Findex"),
    WbIndicatorSpec("FB.CBK.BRCH.P5", "imf_fas_branches_per_100k", "IMF Financial Access Survey"),
    WbIndicatorSpec("FB.ATM.TOTL.P5", "imf_fas_atms_per_100k", "IMF Financial Access Survey"),
    WbIndicatorSpec("FS.AST.PRVT.GD.ZS", "wb_private_credit_pct_gdp", "World Bank WDI"),
    WbIndicatorSpec("EG.ELC.ACCS.ZS", "wb_electricity_access_pct", "World Bank WDI"),
    WbIndicatorSpec("EG.CFT.ACCS.ZS", "wb_clean_cooking_pct", "World Bank WDI"),
    WbIndicatorSpec("EG.FEC.RNEW.ZS", "wb_renewable_energy_pct", "World Bank WDI"),
    WbIndicatorSpec("NY.GDP.PCAP.KD", "wb_gdp_per_capita_usd", "World Bank WDI"),
)

GATED_DROPIN_SPECS: tuple[GatedDropinSpec, ...] = (
    GatedDropinSpec(
        dataset_id="corp_esg",
        bronze_filename="corporate_esg_sdg12.csv",
        analytical_grain="firm",
        purpose="Kaggle Global Corporate ESG & Financial Dataset (50K+ firms) for Axis 2 XGBoost",
    ),
    GatedDropinSpec(
        dataset_id="esg_risk",
        bronze_filename="esg_risk_monitoring.csv",
        analytical_grain="firm",
        purpose="Kaggle ESG Risk Monitoring Dataset calibration table",
    ),
    GatedDropinSpec(
        dataset_id="zindi_af",
        bronze_filename="africa_inclusion_micro.csv",
        analytical_grain="individual",
        purpose="Zindi Financial Inclusion in Africa microdata for Axis 1 LightGBM",
    ),
    GatedDropinSpec(
        dataset_id="imf_gb",
        bronze_filename="imf_green_bonds.csv",
        analytical_grain="country_year",
        purpose="IMF Green Bonds issuance depth (2006-2024)",
    ),
    GatedDropinSpec(
        dataset_id="imf_clim",
        bronze_filename="imf_climate_indicators.csv",
        analytical_grain="country_year",
        purpose="IMF Climate Indicators dashboard (env. taxes, subsidies, loan carbon footprint)",
    ),
)

AFRICA_ISO3: frozenset[str] = frozenset(
    {
        "AGO",
        "BDI",
        "BEN",
        "BFA",
        "BWA",
        "CAF",
        "CIV",
        "CMR",
        "COD",
        "COG",
        "COM",
        "CPV",
        "DJI",
        "DZA",
        "EGY",
        "ERI",
        "ETH",
        "GAB",
        "GHA",
        "GIN",
        "GMB",
        "GNB",
        "GNQ",
        "KEN",
        "LBR",
        "LBY",
        "LSO",
        "MAR",
        "MDG",
        "MLI",
        "MOZ",
        "MRT",
        "MUS",
        "MWI",
        "NAM",
        "NER",
        "NGA",
        "RWA",
        "SDN",
        "SEN",
        "SLE",
        "SOM",
        "SSD",
        "STP",
        "SWZ",
        "SYC",
        "TCD",
        "TGO",
        "TUN",
        "TZA",
        "UGA",
        "ZAF",
        "ZMB",
        "ZWE",
    }
)

# Canonical ISO-3 normalization for known historical/alternate codes
ISO3_ALIASES: MappingProxyType[str, str] = MappingProxyType(
    {
        "ZAR": "COD",
        "ROM": "ROU",
        "TMP": "TLS",
        "KSV": "XKX",
    }
)

# World Bank / OWID aggregate pseudo-ISO3 codes excluded from sovereign marts
NON_SOVEREIGN_CODES: frozenset[str] = frozenset(
    {
        "AFE",
        "AFW",
        "ARB",
        "CEB",
        "CSS",
        "EAP",
        "EAR",
        "EAS",
        "ECA",
        "ECS",
        "EMU",
        "EUU",
        "FCS",
        "HIC",
        "HPC",
        "IBD",
        "IBT",
        "IDA",
        "IDB",
        "IDX",
        "INX",
        "LAC",
        "LCN",
        "LDC",
        "LIC",
        "LMC",
        "LMY",
        "LTE",
        "MEA",
        "MIC",
        "MNA",
        "NAC",
        "OED",
        "OSS",
        "PRE",
        "PSS",
        "PST",
        "SAS",
        "SSA",
        "SSF",
        "SST",
        "TEA",
        "TEC",
        "TLA",
        "TMN",
        "TSA",
        "TSS",
        "UMC",
        "WLD",
    }
)
