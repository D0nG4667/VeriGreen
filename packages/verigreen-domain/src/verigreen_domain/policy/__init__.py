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
from verigreen_domain.policy.switches import (
    DEFAULT_SWITCH_ISIC,
    GREEN_SWITCH_CATALOG,
    GreenSwitch,
    SwitchedInputs,
    apply_green_switches,
    build_covenant_remediation,
    resolve_switch_industry,
    switches_for_industry,
)
from verigreen_domain.policy.z3_gate import (
    MAX_GREEN_DISCOUNT_BPS,
    PolicyInput,
    PolicyResult,
    evaluate_green_covenants,
)

__all__ = [
    "DEFAULT_BASE_RATE_BPS",
    "DEFAULT_SWITCH_ISIC",
    "DEFAULT_TERM_MONTHS",
    "GREEN_SWITCH_CATALOG",
    "GreenSwitch",
    "MAX_GREEN_DISCOUNT_BPS",
    "OfferTerms",
    "PolicyInput",
    "PolicyResult",
    "SimulatorParams",
    "SwitchedInputs",
    "amortized_monthly_payment",
    "apply_green_switches",
    "build_covenant_remediation",
    "compute_offer_terms",
    "compute_policy_simulation",
    "evaluate_green_covenants",
    "resolve_switch_industry",
    "round_half_up",
    "switches_for_industry",
]
