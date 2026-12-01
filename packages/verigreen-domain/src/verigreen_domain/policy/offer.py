"""Pure amortized offer-term math for Z3-approved green working-capital loans."""

from __future__ import annotations

import math
from dataclasses import dataclass

DEFAULT_TERM_MONTHS = 12
DEFAULT_BASE_RATE_BPS = 1800


def round_half_up(value: float, digits: int = 2) -> float:
    """Round half away from zero so Python and the browser offline engine agree exactly."""
    factor = 10.0**digits
    scaled = abs(value) * factor
    rounded = math.floor(scaled + 0.5 + 1e-9) / factor
    if rounded == 0.0:
        return 0.0
    return rounded if value >= 0 else -rounded


def amortized_monthly_payment(
    principal_usd: float, annual_rate_bps: int, term_months: int
) -> float:
    """Return the level monthly instalment for a fully amortizing loan (unrounded)."""
    if term_months <= 0:
        raise ValueError("term_months must be positive.")
    if principal_usd <= 0:
        return 0.0
    monthly_rate = annual_rate_bps / 10_000.0 / 12.0
    if monthly_rate == 0.0:
        return principal_usd / term_months
    growth = (1.0 + monthly_rate) ** term_months
    return principal_usd * monthly_rate * growth / (growth - 1.0)


@dataclass(frozen=True)
class OfferTerms:
    """Borrower-facing offer derived only from a Z3-proven discount (never computed by React)."""

    principal_usd: float
    term_months: int
    base_rate_bps: int
    green_rate_discount_bps: int
    approved_rate_bps: int
    base_monthly_payment_usd: float
    monthly_payment_usd: float
    base_total_interest_usd: float
    total_interest_usd: float
    interest_saved_usd: float


def compute_offer_terms(
    principal_usd: float,
    green_rate_discount_bps: int,
    *,
    term_months: int = DEFAULT_TERM_MONTHS,
    base_rate_bps: int = DEFAULT_BASE_RATE_BPS,
) -> OfferTerms:
    """Compute base vs discounted amortized instalments and interest saved over the term."""
    if principal_usd < 0:
        raise ValueError("principal_usd must be non-negative.")
    if green_rate_discount_bps < 0:
        raise ValueError("green_rate_discount_bps must be non-negative.")
    if green_rate_discount_bps > base_rate_bps:
        raise ValueError("green_rate_discount_bps cannot exceed base_rate_bps.")
    approved_rate_bps = base_rate_bps - green_rate_discount_bps
    base_payment = amortized_monthly_payment(principal_usd, base_rate_bps, term_months)
    approved_payment = amortized_monthly_payment(principal_usd, approved_rate_bps, term_months)
    base_interest = max(0.0, base_payment * term_months - principal_usd)
    approved_interest = max(0.0, approved_payment * term_months - principal_usd)
    return OfferTerms(
        principal_usd=round_half_up(principal_usd),
        term_months=term_months,
        base_rate_bps=base_rate_bps,
        green_rate_discount_bps=green_rate_discount_bps,
        approved_rate_bps=approved_rate_bps,
        base_monthly_payment_usd=round_half_up(base_payment),
        monthly_payment_usd=round_half_up(approved_payment),
        base_total_interest_usd=round_half_up(base_interest),
        total_interest_usd=round_half_up(approved_interest),
        interest_saved_usd=round_half_up(base_interest - approved_interest),
    )
