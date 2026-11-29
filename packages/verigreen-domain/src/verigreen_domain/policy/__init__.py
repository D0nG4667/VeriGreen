"""Formal policy gate package."""

from __future__ import annotations

from verigreen_domain.policy.offer import (
    DEFAULT_BASE_RATE_BPS,
    DEFAULT_TERM_MONTHS,
    OfferTerms,
    amortized_monthly_payment,
    compute_offer_terms,
    round_half_up,
)
from verigreen_domain.policy.simulator import SimulatorParams, compute_policy_simulation
from verigreen_domain.policy.z3_gate import (
    MAX_GREEN_DISCOUNT_BPS,
    PolicyInput,
    PolicyResult,
    evaluate_green_covenants,
)

__all__ = [
    "DEFAULT_BASE_RATE_BPS",
    "DEFAULT_TERM_MONTHS",
    "MAX_GREEN_DISCOUNT_BPS",
    "OfferTerms",
    "PolicyInput",
    "PolicyResult",
    "SimulatorParams",
    "amortized_monthly_payment",
    "compute_offer_terms",
    "compute_policy_simulation",
    "evaluate_green_covenants",
    "round_half_up",
]
