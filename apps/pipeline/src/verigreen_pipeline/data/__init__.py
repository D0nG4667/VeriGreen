"""Polars Medallion SSOT data layer for VeriGreen (Bronze -> Silver -> Gold)."""

from __future__ import annotations

from verigreen_pipeline.data.config import (
    AFRICA_ISO3,
    GATED_DROPIN_SPECS,
    OPEN_CSV_SOURCES,
    WB_INDICATOR_SPECS,
)
from verigreen_pipeline.data.gold import build_medallion_gold
from verigreen_pipeline.data.ingestion import fetch_all_open_data, inspect_gated_dropins
from verigreen_pipeline.data.silver import build_silver_tables

__all__ = [
    "AFRICA_ISO3",
    "GATED_DROPIN_SPECS",
    "OPEN_CSV_SOURCES",
    "WB_INDICATOR_SPECS",
    "build_medallion_gold",
    "build_silver_tables",
    "fetch_all_open_data",
    "inspect_gated_dropins",
]
