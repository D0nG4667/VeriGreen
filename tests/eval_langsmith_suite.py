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

from verigreen_ai.workflows.underwriting_graph import UnderwritingRunner
from verigreen_db.repositories import InMemoryREALedgerRepository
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

ROOT = Path(__file__).resolve().parents[1]
FIXTURES_PATH = ROOT / "tests" / "fixtures" / "gold_30_cases.json"
REPORT_PATH = ROOT / "docs" / "ACCURACY_REPORT.md"
DATASET_NAME = "verigreen-gold-underwriting-v1"


def load_gold_examples() -> list[dict[str, Any]]:
    """Load the curated 30-case gold evaluation suite."""
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


def run_verigreen_pipeline(inputs: dict[str, Any]) -> dict[str, Any]:
    """Run an isolated 5-phase LangGraph underwriting workflow across Phase 3 guards & Z3."""
    repo = InMemoryREALedgerRepository()
    runner = UnderwritingRunner(repo=repo, repo_root=ROOT, allow_eval_score_override=True)
    result = runner.start(dict(inputs))
    if result.get("final_decision") == "AWAITING_CONSENT":
        result = runner.resume_consent(str(result["application_id"]), approved=True)

    z3_res = dict(result.get("z3_result") or {})
    return {
        "verdict": result.get("final_decision", "REJECTED"),
        "z3_status": z3_res.get("z3_status", "UNSAT"),
        "skeptic_status": result.get("skeptic_verdict", "REFUTED"),
        "violated_covenants": list(z3_res.get("violated_covenants") or []),
        "evidence_call_ids": list(result.get("evidence_call_ids") or []),
        "record_hash": result.get("record_hash") or ("0" * 64),
        "memo": result.get("analysis_memo") or "",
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
        "- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile",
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
    ont_results_path = (
        ROOT / "packages" / "verigreen-evals" / "results" / "ontology_eval_results.json"
    )
    if ont_results_path.is_file():
        ont_summary = json.loads(ont_results_path.read_text(encoding="utf-8"))
        lines.extend(
            [
                "",
                "## 4. Certified Semantic Layer (Auto Ontology Control vs. Treatment SQL Eval)",
                "",
                "| Metric | Control (Raw DDL) | Treatment (Certified Ontology) |",
                "| :--- | ---: | ---: |",
                (
                    f"| `exact_match_12q` | {ont_summary['control_exact_match']:.4f} "
                    f"| {ont_summary['treatment_exact_match']:.4f} |"
                ),
                (
                    f"| `unanswerable_refusal` | {ont_summary['control_unanswerable_refusal']:.4f} "
                    f"| {ont_summary['treatment_unanswerable_refusal']:.4f} |"
                ),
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
    case_records: list[dict[str, Any]] = []

    for ex in examples:
        out = run_verigreen_pipeline(ex["inputs"])
        ref = ex["reference_outputs"]
        all_outputs.append(out)
        all_refs.append(ref)
        case_records.append(
            {
                "case_id": ex.get("case_id", ""),
                "category": ex.get("category", ""),
                "expected_verdict": ref.get("expected_verdict", ""),
                "actual_verdict": out.get("verdict", ""),
                "expected_z3_status": ref.get("expected_z3_status", ""),
                "actual_z3_status": out.get("z3_status", ""),
                "expected_skeptic_status": ref.get("expected_skeptic_status", ""),
                "actual_skeptic_status": out.get("skeptic_status", ""),
                "is_adversarial": bool(ref.get("is_adversarial", False)),
                "violated_covenants": list(out.get("violated_covenants", [])),
            }
        )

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

    gold_results_path = ROOT / "packages" / "verigreen-evals" / "results" / "gold_eval_results.json"
    gold_results_path.parent.mkdir(parents=True, exist_ok=True)
    gold_payload = {
        "generated_utc": datetime.now(UTC).isoformat(),
        "mode": mode,
        "total_cases": len(examples),
        "row_averages": {
            key: round(sum(vals) / len(vals), 4) if vals else 0.0
            for key, vals in row_scores.items()
        },
        "summary_metrics": {str(item["key"]): round(float(item["score"]), 4) for item in summary},
        "cases": case_records,
    }
    gold_results_path.write_text(json.dumps(gold_payload, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {gold_results_path}")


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
