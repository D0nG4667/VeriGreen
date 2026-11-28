"""Formal Z3 SMT Policy & Green Covenant Gate (ADR-001)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict

from z3 import Bool, Real, Solver, sat

MAX_GREEN_DISCOUNT_BPS = 450


@dataclass(frozen=True)
class PolicyInput:
    """Deterministic covenant input figures (never estimated by an LLM)."""

    requested_loan_usd: float
    monthly_verified_revenue_usd: float
    existing_monthly_debt_usd: float
    access_prob: float
    green_efficiency_score: float
    energy_intensity_ratio: float
    skeptic_survived: bool
    term_months: int = 12
    base_rate_bps: int = 1800
    bank_cost_of_funds_bps: int = 1050
    min_spread_bps: int = 250


class PolicyResult(TypedDict):
    """Exact formal proof result returned by Z3."""

    z3_status: Literal["SAT", "UNSAT"]
    approved_eligible: bool
    green_rate_discount_bps: int
    approved_rate_bps: int
    violated_covenants: list[str]


def evaluate_green_covenants(inp: PolicyInput) -> PolicyResult:
    """Evaluate all lending and SDG 12 green covenants via Z3 with unsat_core=True."""
    if inp.term_months <= 0:
        raise ValueError("term_months must be positive.")

    raw_discount = max(0, int((inp.green_efficiency_score - 55.0) * 10))
    max_affordable_discount = max(
        0,
        inp.base_rate_bps - (inp.bank_cost_of_funds_bps + inp.min_spread_bps),
    )
    candidate_discount = min(MAX_GREEN_DISCOUNT_BPS, raw_discount, max_affordable_discount)
    candidate_rate = inp.base_rate_bps - candidate_discount

    solver = Solver()
    solver.set(unsat_core=True)

    loan = Real("loan")
    rev = Real("rev")
    debt = Real("debt")
    green = Real("green")
    energy_ratio = Real("energy_ratio")
    approved_rate = Real("approved_rate")
    min_bank_rate = Real("min_bank_rate")
    skeptic_ok = Bool("skeptic_ok")

    solver.add(
        loan == inp.requested_loan_usd,
        rev == inp.monthly_verified_revenue_usd,
        debt == inp.existing_monthly_debt_usd,
        green == inp.green_efficiency_score,
        energy_ratio == inp.energy_intensity_ratio,
        approved_rate == candidate_rate,
        min_bank_rate == inp.bank_cost_of_funds_bps + inp.min_spread_bps,
        skeptic_ok == inp.skeptic_survived,
    )

    monthly_installment = loan / inp.term_months
    rules = (
        ("RULE_SKEPTIC_PROOF_SURVIVED", skeptic_ok == True),  # noqa: E712
        (
            "RULE_MAX_DSR_40_PCT",
            (rev > 0) & (loan > 0) & (debt + monthly_installment <= rev * 0.40),
        ),
        ("RULE_SDG12_MIN_GREEN_SCORE_55", green >= 55.0),
        (
            "RULE_MAX_ENERGY_INTENSITY_25_PCT",
            (energy_ratio >= 0.0) & (energy_ratio <= 0.25),
        ),
        ("RULE_MAX_LOAN_3X_MONTHLY_REV", loan <= rev * 3.0),
        ("RULE_MIN_BANK_SPREAD_FLOOR", approved_rate >= min_bank_rate),
    )

    solver.push()
    for rule_id, expr in rules:
        solver.assert_and_track(expr, rule_id)

    if solver.check() == sat:
        return PolicyResult(
            z3_status="SAT",
            approved_eligible=True,
            green_rate_discount_bps=candidate_discount,
            approved_rate_bps=candidate_rate,
            violated_covenants=[],
        )

    violated = {str(core_item) for core_item in solver.unsat_core()}
    solver.pop()
    for rule_id, expr in rules:
        if rule_id in violated:
            continue
        solver.push()
        solver.assert_and_track(expr, rule_id)
        if solver.check() != sat:
            violated.add(rule_id)
        solver.pop()

    return PolicyResult(
        z3_status="UNSAT",
        approved_eligible=False,
        green_rate_discount_bps=0,
        approved_rate_bps=inp.base_rate_bps,
        violated_covenants=sorted(violated),
    )
