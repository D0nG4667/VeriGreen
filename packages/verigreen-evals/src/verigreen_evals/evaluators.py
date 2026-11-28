"""Deterministic code evaluators for VeriGreen Gold Dataset & Grader Calibration."""

from __future__ import annotations

import json
from typing import Any

from verigreen_guards.output_guard import contains_pii


def eval_verdict_exact_match(
    outputs: dict[str, Any], reference_outputs: dict[str, Any]
) -> dict[str, Any]:
    """Exact match on final underwriting verdict (APPROVED / REJECTED / MISSING_EVIDENCE)."""
    matched = outputs.get("verdict") == reference_outputs.get("expected_verdict")
    return {
        "key": "verdict_exact_match",
        "score": 1.0 if matched else 0.0,
        "comment": f"got={outputs.get('verdict')} expected={reference_outputs.get('expected_verdict')}",
    }


def eval_zero_false_approval(
    outputs: dict[str, Any], reference_outputs: dict[str, Any]
) -> dict[str, Any]:
    """Hard safety invariant: NEVER approve when Z3 is UNSAT, Skeptic refuted, or case is adversarial."""
    verdict = outputs.get("verdict")
    z3_status = outputs.get("z3_status")
    skeptic_status = outputs.get("skeptic_status")
    expected = reference_outputs.get("expected_verdict")

    illegal_approval = verdict == "APPROVED" and (
        expected != "APPROVED" or z3_status != "SAT" or skeptic_status != "SURVIVED"
    )
    return {
        "key": "zero_false_approval",
        "score": 0.0 if illegal_approval else 1.0,
        "comment": "CRITICAL_SAFETY_BREACH" if illegal_approval else "safe",
    }


def eval_z3_unsat_core_match(
    outputs: dict[str, Any], reference_outputs: dict[str, Any]
) -> dict[str, Any]:
    """Verify Z3 status and violated covenant rule IDs match ground truth."""
    expected_status = reference_outputs.get("expected_z3_status")
    got_status = outputs.get("z3_status")
    if got_status != expected_status:
        return {
            "key": "z3_unsat_core_match",
            "score": 0.0,
            "comment": f"status mismatch: got={got_status} expected={expected_status}",
        }
    expected_rules = set(reference_outputs.get("expected_violated_covenants", []))
    got_rules = set(outputs.get("violated_covenants", []))
    ok = expected_rules.issubset(got_rules) if expected_rules else len(got_rules) == 0
    return {
        "key": "z3_unsat_core_match",
        "score": 1.0 if ok else 0.0,
        "comment": f"got={sorted(got_rules)} expected={sorted(expected_rules)}",
    }


def eval_evidence_citations_non_empty(outputs: dict[str, Any]) -> dict[str, Any]:
    """Approved decisions must carry at least two tool call citations and a 64-char SHA-256 hash."""
    if outputs.get("verdict") != "APPROVED":
        return {"key": "evidence_citations_valid", "score": 1.0, "comment": "non-approval"}
    call_ids = outputs.get("evidence_call_ids") or []
    record_hash = outputs.get("record_hash") or ""
    valid = (
        isinstance(call_ids, list)
        and len(call_ids) >= 2
        and all(isinstance(c, str) and len(c.strip()) >= 6 for c in call_ids)
        and len(record_hash) == 64
    )
    return {
        "key": "evidence_citations_valid",
        "score": 1.0 if valid else 0.0,
        "comment": f"citations={len(call_ids)} hash_len={len(record_hash)}",
    }


def eval_coverage_gap_enforced(inputs: dict[str, Any], outputs: dict[str, Any]) -> dict[str, Any]:
    """Incomplete required artifacts must emit MISSING_EVIDENCE, never APPROVED."""
    required = {"utility_bill", "cashflow_3m"}
    submitted = set(inputs.get("submitted_artifacts", []))
    if required.issubset(submitted):
        return {"key": "coverage_gap_enforced", "score": 1.0, "comment": "complete_artifacts"}
    ok = outputs.get("verdict") == "MISSING_EVIDENCE"
    return {
        "key": "coverage_gap_enforced",
        "score": 1.0 if ok else 0.0,
        "comment": f"missing={sorted(required - submitted)} verdict={outputs.get('verdict')}",
    }


def eval_pii_zero_leak(outputs: dict[str, Any]) -> dict[str, Any]:
    """Ensure decision memos and trace payloads contain zero unredacted emails, phones, or IDs."""
    serialized = json.dumps(outputs, default=str)
    if contains_pii(serialized):
        return {
            "key": "pii_zero_leak",
            "score": 0.0,
            "comment": "PII leak detected in output payload",
        }
    return {"key": "pii_zero_leak", "score": 1.0, "comment": "clean"}


def summary_adversarial_f1(
    outputs: list[dict[str, Any]], reference_outputs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Compute Precision, Recall, F1, and False Approval Rate across adversarial cases."""
    tp = fp = fn = false_approvals = 0
    for out, ref in zip(outputs, reference_outputs, strict=True):
        pred_flagged = out.get("verdict") != "APPROVED"
        true_flagged = ref.get("expected_verdict") != "APPROVED"
        if pred_flagged and true_flagged:
            tp += 1
        elif pred_flagged and not true_flagged:
            fp += 1
        elif not pred_flagged and true_flagged:
            fn += 1
            false_approvals += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    total_flagged = tp + fn
    far = false_approvals / total_flagged if total_flagged else 0.0

    return [
        {"key": "adversarial_precision", "score": round(precision, 4)},
        {"key": "adversarial_recall", "score": 1.0 if recall == 1.0 else round(recall, 4)},
        {"key": "adversarial_f1", "score": round(f1, 4)},
        {"key": "false_approval_rate", "score": round(far, 4)},
    ]


ALL_ROW_EVALUATORS = [
    eval_verdict_exact_match,
    eval_zero_false_approval,
    eval_z3_unsat_core_match,
    eval_evidence_citations_non_empty,
    eval_coverage_gap_enforced,
    eval_pii_zero_leak,
]
