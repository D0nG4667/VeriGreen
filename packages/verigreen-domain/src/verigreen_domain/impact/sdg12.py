"""Borrower-level SDG 12 impact estimate anchored on the verified country Ember grid factor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from verigreen_domain.policy.offer import round_half_up

IMPACT_METHOD_ID = "solar_grid_displacement_v1"
DEFAULT_UNIT_TARIFF_USD = 0.12
MAX_SOLAR_SHARE_FOR_DISPLACEMENT = 0.90

GridFactorSourceId = Literal["ember_country", "unavailable"]


@dataclass(frozen=True)
class Sdg12ImpactEstimate:
    """Modelled annual solar displacement and avoided emissions for one borrower."""

    country_iso3: str
    method_id: str
    is_estimate: bool
    annual_grid_kwh: float
    kwh_displaced_annual: float
    tco2e_avoided_annual: float
    grid_factor_gco2_per_kwh: float | None
    grid_factor_source_id: GridFactorSourceId
    method_note: str


def estimate_sdg12_impact(
    *,
    country_iso3: str,
    monthly_energy_spend_usd: float,
    claimed_solar_share_pct: float,
    ember_gco2_per_kwh: float | None,
    unit_tariff_usd: float = DEFAULT_UNIT_TARIFF_USD,
    monthly_grid_kwh: float | None = None,
) -> Sdg12ImpactEstimate:
    """Estimate solar kWh displacing grid power and the CO2e avoided with the country Ember factor.

    Remaining grid kWh G (metered or spend / tariff) plus solar share s implies solar kWh
    G * s / (1 - s); s is capped at 90% so off-grid claims cannot inflate the estimate.
    """
    iso3 = country_iso3.strip().upper()[:3]
    if monthly_grid_kwh is not None and monthly_grid_kwh > 0:
        annual_grid_kwh = monthly_grid_kwh * 12.0
    elif unit_tariff_usd > 0 and monthly_energy_spend_usd > 0:
        annual_grid_kwh = monthly_energy_spend_usd * 12.0 / unit_tariff_usd
    else:
        annual_grid_kwh = 0.0

    share = min(max(claimed_solar_share_pct, 0.0) / 100.0, MAX_SOLAR_SHARE_FOR_DISPLACEMENT)
    kwh_displaced = annual_grid_kwh * share / (1.0 - share)

    has_factor = ember_gco2_per_kwh is not None and ember_gco2_per_kwh >= 0.0
    factor = float(ember_gco2_per_kwh) if has_factor and ember_gco2_per_kwh is not None else None
    tco2e = kwh_displaced * factor / 1_000_000.0 if factor is not None else 0.0
    source_id: GridFactorSourceId = "ember_country" if factor is not None else "unavailable"

    if factor is None:
        note = (
            f"Estimate only: no verified Ember grid factor for {iso3}, so avoided CO2e is "
            "reported as 0 rather than assumed."
        )
    else:
        note = (
            f"Estimate: solar kWh displacing grid power x {iso3} Ember grid factor "
            f"({round_half_up(factor)} gCO2/kWh). Solar share capped at 90%."
        )

    return Sdg12ImpactEstimate(
        country_iso3=iso3,
        method_id=IMPACT_METHOD_ID,
        is_estimate=True,
        annual_grid_kwh=round_half_up(annual_grid_kwh),
        kwh_displaced_annual=round_half_up(kwh_displaced),
        tco2e_avoided_annual=round_half_up(tco2e, 3),
        grid_factor_gco2_per_kwh=round_half_up(factor) if factor is not None else None,
        grid_factor_source_id=source_id,
        method_note=note,
    )
