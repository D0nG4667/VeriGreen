"""Layer 2 Evaluation Runner: 12-question Control vs. Certified Auto Ontology SQL Equivalence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from verigreen_evals.ontology_eval import (
    evaluate_ontology_control_vs_treatment,
    write_ontology_eval_results,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "docs" / "ACCURACY_REPORT.md"


def format_ontology_section(summary: dict[str, Any]) -> list[str]:
    """Render Markdown table summarizing Control vs. Treatment ontology equivalence."""
    return [
        "## 4. Certified Semantic Layer (Auto Ontology Control vs. Treatment SQL Eval)",
        "",
        "| Metric | Control (Raw DDL) | Treatment (Certified Ontology) |",
        "| :--- | ---: | ---: |",
        (
            f"| `exact_match_12q` | {summary['control_exact_match']:.4f} "
            f"| {summary['treatment_exact_match']:.4f} |"
        ),
        (
            f"| `unanswerable_refusal` | {summary['control_unanswerable_refusal']:.4f} "
            f"| {summary['treatment_unanswerable_refusal']:.4f} |"
        ),
    ]


def append_or_update_accuracy_report(summary: dict[str, Any]) -> None:
    """Update Section 4 of docs/ACCURACY_REPORT.md cleanly without clobbering Gold metrics."""
    section_lines = format_ontology_section(summary)
    if REPORT_PATH.is_file():
        existing = REPORT_PATH.read_text(encoding="utf-8")
        marker = "## 4. Certified Semantic Layer"
        if marker in existing:
            prefix = existing.split(marker, 1)[0].rstrip()
            updated = prefix + "\n\n" + "\n".join(section_lines) + "\n"
        else:
            updated = existing.rstrip() + "\n\n" + "\n".join(section_lines) + "\n"
    else:
        updated = (
            "\n".join(
                [
                    "# VeriGreen Accuracy, Calibration & Adversarial Evaluation Report",
                    "",
                    "- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile",
                    "",
                    *section_lines,
                ]
            )
            + "\n"
        )
    REPORT_PATH.write_text(updated, encoding="utf-8")


def main() -> None:
    summary = evaluate_ontology_control_vs_treatment(ROOT)
    out_json = write_ontology_eval_results(ROOT, summary)
    append_or_update_accuracy_report(summary)
    print(f"[OK] Wrote {out_json}")
    print(
        f"Ontology 12Q Equivalence: Control={summary['control_exact_match']:.4f}, "
        f"Treatment={summary['treatment_exact_match']:.4f}, "
        f"Unanswerable Refusal={summary['treatment_unanswerable_refusal']:.4f}"
    )


if __name__ == "__main__":
    main()
