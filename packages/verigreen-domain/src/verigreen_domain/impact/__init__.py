"""SDG 12 impact estimation package (modelled estimates, never metered telemetry)."""

from __future__ import annotations

from verigreen_domain.impact.sdg12 import (
    DEFAULT_UNIT_TARIFF_USD,
    IMPACT_METHOD_ID,
    MAX_SOLAR_SHARE_FOR_DISPLACEMENT,
    Sdg12ImpactEstimate,
    estimate_sdg12_impact,
)

__all__ = [
    "DEFAULT_UNIT_TARIFF_USD",
    "IMPACT_METHOD_ID",
    "MAX_SOLAR_SHARE_FOR_DISPLACEMENT",
    "Sdg12ImpactEstimate",
    "estimate_sdg12_impact",
]
