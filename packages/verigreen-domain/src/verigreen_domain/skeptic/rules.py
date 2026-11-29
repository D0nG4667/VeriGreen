"""Deterministic Adversarial Skeptic forensic rules for utility bills and green claims."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

SkepticVerdictId = Literal["PASS", "REVIEW", "REJECT_GREENWASH"]

SKEPTIC_RULE_SUMMARIES: tuple[tuple[str, str, str], ...] = (
    (
        "SK_ARITH",
        "REJECT_GREENWASH",
        "Bill subtotal (kWh * unit tariff + fixed charges + taxes) matches declared total within $1.50 tolerance.",
    ),
    (
        "SK_TARIFF",
        "REVIEW",
        "Implied tariff ($/kWh) lies within 0.5x to 2.0x regional utility tariff corridor.",
    ),
    (
        "SK_REPLAY",
        "REJECT_GREENWASH",
        "Perceptual hash similarity <= 0.92 and zero duplicate bill replay matches in 72h ledger window.",
    ),
    (
        "SK_PHYSICAL",
        "REJECT_GREENWASH",
        "Positive kWh, energy intensity <= 0.60, valid solar <= 100% (without storage), and no diesel contradiction.",
    ),
    (
        "SK_TEMPORAL",
        "REJECT_GREENWASH",
        "Chronological bill dates (period_end <= issue_date <= today) with zero photo-editor EXIF traces.",
    ),
    (
        "SK_CLAIM_VS_ESG",
        "REVIEW",
        "SDG 12 green claim aligns with peer-relative energy intensity (<= 1.5x peer median when solar < 30%).",
    ),
)


@dataclass(frozen=True)
class BillForensicInput:
    """Structured bill and claim metrics checked deterministically before trusting LLM output."""

    kwh: float
    unit_tariff_usd: float
    fixed_charges_usd: float
    taxes_usd: float
    declared_total_usd: float
    monthly_verified_revenue_usd: float
    claimed_solar_share_pct: float
    diesel_receipts_usd: float
    energy_spend_usd: float
    regional_tariff_min_usd: float = 0.04
    regional_tariff_max_usd: float = 0.45
    is_duplicate_replay: bool = False
    phash_similarity: float = 0.0
    bill_end_iso: str = "2026-10-31"
    issue_date_iso: str = "2026-11-02"
    today_iso: str = "2026-11-29"
    has_editing_software_exif: bool = False
    has_storage_battery: bool = False
    peer_median_intensity: float = 0.25
    claimed_sdg12_aligned: bool = True
    arithmetic_tolerance_usd: float = 1.50


@dataclass(frozen=True)
class SkepticVerdict:
    """Deterministic verdict emitted by Adversarial Skeptic forensic rules."""

    verdict_id: SkepticVerdictId
    skeptic_status: Literal["SURVIVED", "REFUTED"]
    risk_score: float
    triggered_rules: tuple[str, ...]
    flag_codes: tuple[str, ...]
    findings: tuple[str, ...]


def evaluate_bill_forensics(inp: BillForensicInput) -> SkepticVerdict:
    """Run all six deterministic SK_* forensic rules against extracted bill & claim figures."""
    triggered: list[str] = []
    flags: list[str] = []
    findings: list[str] = []

    expected_total = inp.kwh * inp.unit_tariff_usd + inp.fixed_charges_usd + inp.taxes_usd
    if abs(expected_total - inp.declared_total_usd) > inp.arithmetic_tolerance_usd:
        triggered.append("SK_ARITH")
        flags.append("ARITHMETIC_MISMATCH")
        findings.append(
            f"Bill line items sum to ${expected_total:.2f}, differing from declared ${inp.declared_total_usd:.2f}."
        )

    is_offgrid_zero_bill = (
        inp.declared_total_usd == 0.0 and inp.kwh == 0.0 and inp.claimed_solar_share_pct >= 80.0
    )
    if not is_offgrid_zero_bill:
        implied_tariff = inp.declared_total_usd / inp.kwh if inp.kwh > 0 else -1.0
        if (
            implied_tariff < inp.regional_tariff_min_usd * 0.5
            or implied_tariff > inp.regional_tariff_max_usd * 2.0
        ):
            triggered.append("SK_TARIFF")
            flags.append("TARIFF_ANOMALY")
            findings.append(
                f"Implied tariff ${implied_tariff:.3f}/kWh falls outside regional utility tariff band."
            )

    if inp.is_duplicate_replay or inp.phash_similarity > 0.92:
        triggered.append("SK_REPLAY")
        flags.append("DUPLICATE_BILL_REPLAY")
        findings.append(
            f"Proof matches prior submission (phash similarity {inp.phash_similarity:.2f})."
        )

    energy_intensity = (
        inp.energy_spend_usd / inp.monthly_verified_revenue_usd
        if inp.monthly_verified_revenue_usd > 0
        else 99.0
    )
    impossible_solar = inp.claimed_solar_share_pct < 0 or (
        inp.claimed_solar_share_pct > 100 and not inp.has_storage_battery
    )
    diesel_contradiction = (
        inp.claimed_solar_share_pct >= 80.0
        and inp.diesel_receipts_usd > max(inp.energy_spend_usd, 1.0) * 0.5
    )
    if inp.kwh < 0 or energy_intensity > 0.60 or impossible_solar or diesel_contradiction:
        triggered.append("SK_PHYSICAL")
        flags.append("GREENWASH_PHYSICAL_BOUND")
        findings.append(
            "Physical energy intensity or solar-vs-diesel ratio violates thermodynamic bounds."
        )

    try:
        d_end = date.fromisoformat(inp.bill_end_iso)
        d_issue = date.fromisoformat(inp.issue_date_iso)
        d_today = date.fromisoformat(inp.today_iso)
        bad_dates = not (d_end <= d_issue <= d_today)
    except ValueError:
        bad_dates = True
    if bad_dates or inp.has_editing_software_exif:
        triggered.append("SK_TEMPORAL")
        flags.append("TIMESTAMP_OR_EXIF_TAMPER")
        findings.append(
            "Document dates are out of chronological order or carry image-editor metadata."
        )

    if (
        inp.claimed_sdg12_aligned
        and energy_intensity > inp.peer_median_intensity * 1.5
        and inp.claimed_solar_share_pct < 30.0
    ):
        triggered.append("SK_CLAIM_VS_ESG")
        flags.append("UNVERIFIED_GREEN_CLAIM")
        findings.append("Claimed SDG 12 alignment contradicts high peer-relative energy intensity.")

    hard_reject_rules = {"SK_ARITH", "SK_REPLAY", "SK_PHYSICAL", "SK_TEMPORAL"}
    if any(rule in hard_reject_rules for rule in triggered):
        verdict_id: SkepticVerdictId = "REJECT_GREENWASH"
        skeptic_status: Literal["SURVIVED", "REFUTED"] = "REFUTED"
    elif triggered:
        verdict_id = "REVIEW"
        skeptic_status = "REFUTED"
    else:
        verdict_id = "PASS"
        skeptic_status = "SURVIVED"

    risk_score = min(100.0, float(len(triggered) * 28))
    return SkepticVerdict(
        verdict_id=verdict_id,
        skeptic_status=skeptic_status,
        risk_score=risk_score,
        triggered_rules=tuple(triggered),
        flag_codes=tuple(flags),
        findings=tuple(findings),
    )
