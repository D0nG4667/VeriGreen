"""Pure industry-specific SDG 12 Green Switch catalog and deterministic covenant delta engine."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from verigreen_domain.policy.offer import round_half_up
from verigreen_domain.schemas import COVENANT_BY_ID


@dataclass(frozen=True)
class GreenSwitch:
    """Single actionable efficiency upgrade a borrower can commit to before offer acceptance."""

    switch_id: str
    industry_isic: str
    title: str
    subtitle: str
    solar_share_delta_pct: float
    energy_spend_delta_pct: float
    diesel_delta_pct: float
    green_score_delta: float


@dataclass(frozen=True)
class SwitchedInputs:
    """Deterministic post-switch operating parameters passed to ML scoring and Z3."""

    industry_isic: str
    selected_switch_ids: tuple[str, ...]
    claimed_solar_share_pct: float
    energy_spend_usd: float
    diesel_receipts_usd: float
    green_score_delta: float


GREEN_SWITCH_CATALOG: tuple[GreenSwitch, ...] = (
    # Cold-chain & agro storage (aligned with Figma frame 1:956)
    GreenSwitch(
        switch_id="cold_offpeak_shift",
        industry_isic="C10_AGRO_COLDCHAIN",
        title="Shift peak cold-room load",
        subtitle="Run it off-peak",
        solar_share_delta_pct=8.0,
        energy_spend_delta_pct=-0.12,
        diesel_delta_pct=-0.20,
        green_score_delta=4.5,
    ),
    GreenSwitch(
        switch_id="cold_solar_water_pump",
        industry_isic="C10_AGRO_COLDCHAIN",
        title="Add a solar water pump",
        subtitle="Cuts diesel use",
        solar_share_delta_pct=15.0,
        energy_spend_delta_pct=-0.15,
        diesel_delta_pct=-0.75,
        green_score_delta=7.5,
    ),
    GreenSwitch(
        switch_id="cold_door_seals",
        industry_isic="C10_AGRO_COLDCHAIN",
        title="Fix cold-room door seals",
        subtitle="Less cooling waste",
        solar_share_delta_pct=4.0,
        energy_spend_delta_pct=-0.10,
        diesel_delta_pct=-0.10,
        green_score_delta=4.0,
    ),
    # Solar kiosks & retail shops
    GreenSwitch(
        switch_id="kiosk_led_retrofits",
        industry_isic="G47_SOLAR_KIOSK",
        title="Swap to DC LED lighting",
        subtitle="Cuts evening draw",
        solar_share_delta_pct=10.0,
        energy_spend_delta_pct=-0.14,
        diesel_delta_pct=-0.30,
        green_score_delta=5.0,
    ),
    GreenSwitch(
        switch_id="kiosk_battery_limiter",
        industry_isic="G47_SOLAR_KIOSK",
        title="Add battery charge limiter",
        subtitle="Protects solar storage",
        solar_share_delta_pct=14.0,
        energy_spend_delta_pct=-0.16,
        diesel_delta_pct=-0.65,
        green_score_delta=7.0,
    ),
    GreenSwitch(
        switch_id="kiosk_midday_charging",
        industry_isic="G47_SOLAR_KIOSK",
        title="Shift charging to midday",
        subtitle="Uses peak solar",
        solar_share_delta_pct=8.0,
        energy_spend_delta_pct=-0.08,
        diesel_delta_pct=-0.25,
        green_score_delta=4.0,
    ),
    # Agro-processing & small manufacturing
    GreenSwitch(
        switch_id="agro_solar_dryer",
        industry_isic="A01_AGRO_PROCESSING",
        title="Pre-dry crop on solar racks",
        subtitle="Cuts burner fuel",
        solar_share_delta_pct=14.0,
        energy_spend_delta_pct=-0.16,
        diesel_delta_pct=-0.60,
        green_score_delta=7.0,
    ),
    GreenSwitch(
        switch_id="agro_motor_vfd",
        industry_isic="A01_AGRO_PROCESSING",
        title="Add soft-start motor drive",
        subtitle="Lowers peak draw",
        solar_share_delta_pct=6.0,
        energy_spend_delta_pct=-0.12,
        diesel_delta_pct=-0.20,
        green_score_delta=4.5,
    ),
    GreenSwitch(
        switch_id="agro_husk_briquettes",
        industry_isic="A01_AGRO_PROCESSING",
        title="Reuse husk fuel over diesel",
        subtitle="Turns waste into heat",
        solar_share_delta_pct=12.0,
        energy_spend_delta_pct=-0.18,
        diesel_delta_pct=-0.70,
        green_score_delta=6.5,
    ),
)

_ISIC_PREFIX_TO_CANONICAL: tuple[tuple[str, str], ...] = (
    ("C10", "C10_AGRO_COLDCHAIN"),
    ("G47", "G47_SOLAR_KIOSK"),
    ("A01", "A01_AGRO_PROCESSING"),
)
DEFAULT_SWITCH_ISIC = "C10_AGRO_COLDCHAIN"


def resolve_switch_industry(industry_isic: str) -> str:
    """Resolve an applicant industry code to its canonical green switch catalog key."""
    norm = industry_isic.strip().upper()
    if any(sw.industry_isic == norm for sw in GREEN_SWITCH_CATALOG):
        return norm
    for prefix, target in _ISIC_PREFIX_TO_CANONICAL:
        if norm.startswith(prefix):
            return target
    return DEFAULT_SWITCH_ISIC


def switches_for_industry(industry_isic: str) -> tuple[GreenSwitch, ...]:
    """Return the ordered set of Green Switches for a borrower's industry sector."""
    canonical = resolve_switch_industry(industry_isic)
    return tuple(sw for sw in GREEN_SWITCH_CATALOG if sw.industry_isic == canonical)


def apply_green_switches(
    *,
    industry_isic: str,
    switch_ids: Sequence[str],
    claimed_solar_share_pct: float,
    energy_spend_usd: float,
    diesel_receipts_usd: float,
) -> SwitchedInputs:
    """Apply selected Green Switches deterministically and validate catalog membership."""
    canonical = resolve_switch_industry(industry_isic)
    catalog = switches_for_industry(canonical)
    by_id = {sw.switch_id: sw for sw in catalog}
    requested = set(switch_ids)
    unknown = sorted(requested - set(by_id.keys()))
    if unknown:
        raise ValueError(f"Unknown green switch for {canonical}: {', '.join(unknown)}")

    ordered = tuple(sw for sw in catalog if sw.switch_id in requested)
    solar = claimed_solar_share_pct
    spend_mult = 1.0
    diesel_mult = 1.0
    score_delta = 0.0
    for sw in ordered:
        solar += sw.solar_share_delta_pct
        spend_mult *= 1.0 + sw.energy_spend_delta_pct
        diesel_mult *= 1.0 + sw.diesel_delta_pct
        score_delta += sw.green_score_delta

    adjusted_solar = round_half_up(min(100.0, max(0.0, solar)), 2)
    adjusted_spend = round_half_up(max(0.0, energy_spend_usd * max(0.15, spend_mult)), 2)
    adjusted_diesel = round_half_up(max(0.0, diesel_receipts_usd * max(0.0, diesel_mult)), 2)
    return SwitchedInputs(
        industry_isic=canonical,
        selected_switch_ids=tuple(sw.switch_id for sw in ordered),
        claimed_solar_share_pct=adjusted_solar,
        energy_spend_usd=adjusted_spend,
        diesel_receipts_usd=adjusted_diesel,
        green_score_delta=round_half_up(min(20.0, score_delta), 2),
    )


def build_covenant_remediation(violated_covenants: Sequence[str]) -> list[str]:
    """Return plain-English remediation hints sourced from the domain covenant registry."""
    hints: list[str] = []
    for rule_id in violated_covenants:
        spec = COVENANT_BY_ID.get(rule_id)
        if spec is not None:
            hints.append(spec.remediation_hint)
        else:
            hints.append(f"Resolve rule check: {rule_id}.")
    return hints
