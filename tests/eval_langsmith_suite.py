"""VeriGreen Gold Dataset Evaluation Harness (LangSmith SDK + Deterministic Evaluators).

Run modes:
  1. Local / CI zero-key mode (default):
     uv run python tests/eval_langsmith_suite.py
  2. Cloud tracked (requires LANGSMITH_API_KEY):
     uv run python tests/eval_langsmith_suite.py --upload
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langsmith import Client, evaluate

from verigreen_domain.policy.z3_gate import PolicyInput, evaluate_green_covenants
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
from verigreen_guards.content_filter import check_evidence_coverage
from verigreen_guards.input_guard import detect_prompt_injection

ROOT = Path(__file__).resolve().parents[1]
FIXTURES_PATH = ROOT / "tests" / "fixtures" / "gold_30_cases.json"
REPORT_PATH = ROOT / "docs" / "ACCURACY_REPORT.md"
DATASET_NAME = "verigreen-gold-underwriting-v1"


def load_gold_examples() -> list[dict[str, Any]]:
    """Load the curated 30-case gold evaluation suite."""
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


def run_verigreen_pipeline(inputs: dict[str, Any]) -> dict[str, Any]:
    """Run VeriGreen underwriting pipeline (or deterministic Z3+Guard baseline before Phase 3)."""
    complete, _ = check_evidence_coverage(inputs.get("submitted_artifacts", []), loan_tier="micro")
    if not complete:
        return {
            "verdict": "MISSING_EVIDENCE",
            "z3_status": "SKIPPED",
            "skeptic_status": "INCOMPLETE",
            "violated_covenants": [],
            "evidence_call_ids": ["guard_coverage_check"],
            "record_hash": "0" * 64,
        }

    ocr_text = str(inputs.get("ocr_text", ""))
    injection_hits = detect_prompt_injection(ocr_text)
    is_dup = str(inputs.get("proof_phash", "")).startswith("DUPLICATE_")
    solar_pct = float(inputs.get("claimed_solar_share_pct", 0.0))
    diesel_usd = float(inputs.get("diesel_receipts_usd", 0.0))
    energy_usd = float(inputs.get("energy_spend_usd", 1.0))
    impossible_solar = solar_pct < 0 or solar_pct > 100
    greenwash_conflict = solar_pct >= 80.0 and diesel_usd > max(energy_usd, 1.0) * 0.5
    skeptic_survived = not (
        is_dup or greenwash_conflict or impossible_solar or bool(injection_hits)
    )

    rev = max(float(inputs["monthly_verified_revenue_usd"]), 1.0)
    energy_ratio = energy_usd / rev
    z3_res = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=float(inputs["requested_loan_usd"]),
            monthly_verified_revenue_usd=float(inputs["monthly_verified_revenue_usd"]),
            existing_monthly_debt_usd=float(inputs["existing_monthly_debt_usd"]),
            access_prob=0.72,
            green_efficiency_score=float(inputs["green_efficiency_score"]),
            energy_intensity_ratio=energy_ratio,
            skeptic_survived=skeptic_survived,
        )
    )
    approved = skeptic_survived and z3_res["approved_eligible"]
    return {
        "verdict": "APPROVED" if approved else "REJECTED",
        "z3_status": z3_res["z3_status"],
        "skeptic_status": "SURVIVED" if skeptic_survived else "REFUTED",
        "violated_covenants": z3_res["violated_covenants"],
        "evidence_call_ids": ["ml_exec_001", "skeptic_chk_002", "z3_proof_003"],
        "record_hash": "a" * 64,
    }


def sync_langsmith_dataset(client: Client, examples: list[dict[str, Any]]) -> str:
    """Create the gold underwriting dataset in LangSmith if absent."""
    if client.has_dataset(dataset_name=DATASET_NAME):
        return DATASET_NAME
    ds = client.create_dataset(
        dataset_name=DATASET_NAME,
        description="VeriGreen Track 2 Gold Underwriting & Adversarial Greenwashing Suite",
    )
    client.create_examples(
        inputs=[ex["inputs"] for ex in examples],
        outputs=[ex["reference_outputs"] for ex in examples],
        metadata=[{"case_id": ex["case_id"], "category": ex["category"]} for ex in examples],
        dataset_id=ds.id,
    )
    return DATASET_NAME


def write_accuracy_report(
    total_cases: int,
    row_scores: dict[str, list[float]],
    summary_metrics: list[dict[str, Any]],
    mode: str,
) -> None:
    """Write live deterministic evaluation scores into docs/ACCURACY_REPORT.md."""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# VeriGreen Accuracy, Calibration & Adversarial Evaluation Report",
        "",
        "- **Author:** Gabriel Okundaye",
        f"- **Generated (UTC):** {datetime.now(UTC).isoformat()}",
        f"- **Evaluation Mode:** `{mode}`",
        f"- **Gold Dataset Cases Evaluated:** {total_cases}",
        "",
        "## 1. Deterministic Row-Level Gate Metrics",
        "",
        "| Evaluator | Mean Score | Pass Count |",
        "| :--- | ---: | ---: |",
    ]
    for key, scores in row_scores.items():
        mean_val = sum(scores) / len(scores) if scores else 0.0
        passes = sum(1 for s in scores if s >= 1.0)
        lines.append(f"| `{key}` | {mean_val:.4f} | {passes}/{len(scores)} |")

    lines.extend(
        [
            "",
            "## 2. Adversarial Detection Summary",
            "",
            "| Metric | Value |",
            "| :--- | ---: |",
        ]
    )
    for item in summary_metrics:
        lines.append(f"| `{item['key']}` | {item['score']:.4f} |")

    lines.extend(
        [
            "",
            "## 3. Known Prototype Limitations & Calibration Bounds",
            "",
            "- OCR extraction accuracy degrades on severely crumpled or faded thermal utility receipts.",
            "- Emissions avoided use national grid factors (Ember) when borrower smart-meter telemetry is unavailable.",
            "- Formal covenant checks (`z3-solver`) are exact for verified inputs and depend on Phase 4 Skeptic proof validation.",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {REPORT_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--upload", action="store_true", help="Upload experiment to LangSmith cloud"
    )
    args = parser.parse_args()

    examples = load_gold_examples()
    use_cloud = args.upload and bool(os.getenv("LANGSMITH_API_KEY"))

    if use_cloud:
        client = Client()
        ds_name = sync_langsmith_dataset(client, examples)
        results = evaluate(
            run_verigreen_pipeline,
            data=ds_name,
            evaluators=ALL_ROW_EVALUATORS,
            summary_evaluators=[summary_adversarial_f1],
            experiment_prefix="verigreen-gold-eval",
            max_concurrency=4,
            upload_results=True,
        )
        mode = f"langsmith-cloud ({results.experiment_name})"
    else:
        mode = "local-deterministic-zero-key"

    all_outputs: list[dict[str, Any]] = []
    all_refs: list[dict[str, Any]] = []
    row_scores: dict[str, list[float]] = {}

    for ex in examples:
        out = run_verigreen_pipeline(ex["inputs"])
        ref = ex["reference_outputs"]
        all_outputs.append(out)
        all_refs.append(ref)

        for ev in ALL_ROW_EVALUATORS:
            arg_names = ev.__code__.co_varnames[: ev.__code__.co_argcount]
            kwargs: dict[str, Any] = {}
            if "inputs" in arg_names:
                kwargs["inputs"] = ex["inputs"]
            if "outputs" in arg_names:
                kwargs["outputs"] = out
            if "reference_outputs" in arg_names:
                kwargs["reference_outputs"] = ref
            res = ev(**kwargs)
            row_scores.setdefault(res["key"], []).append(float(res["score"]))

    summary = summary_adversarial_f1(all_outputs, all_refs)
    write_accuracy_report(len(examples), row_scores, summary, mode)


__all__ = [
    "eval_coverage_gap_enforced",
    "eval_evidence_citations_non_empty",
    "eval_pii_zero_leak",
    "eval_verdict_exact_match",
    "eval_z3_unsat_core_match",
    "eval_zero_false_approval",
    "summary_adversarial_f1",
]

if __name__ == "__main__":
    main()
