"""Reusable deterministic evaluation core for VeriGreen."""

from __future__ import annotations

from verigreen_evals.evaluators import (
    ALL_ROW_EVALUATORS,
    eval_coverage_gap_enforced,
    eval_evidence_citations_non_empty,
    eval_pii_zero_leak,
    eval_verdict_exact_match,
    eval_z3_unsat_core_match,
    eval_zero_false_approval,
    summary_adversarial_f1,
)
from verigreen_evals.ontology_eval import (
    ONTOLOGY_EVAL_CASES,
    evaluate_ontology_control_vs_treatment,
    write_ontology_eval_results,
)

__all__ = [
    "ALL_ROW_EVALUATORS",
    "ONTOLOGY_EVAL_CASES",
    "eval_coverage_gap_enforced",
    "eval_evidence_citations_non_empty",
    "eval_pii_zero_leak",
    "eval_verdict_exact_match",
    "eval_z3_unsat_core_match",
    "eval_zero_false_approval",
    "evaluate_ontology_control_vs_treatment",
    "summary_adversarial_f1",
    "write_ontology_eval_results",
]
