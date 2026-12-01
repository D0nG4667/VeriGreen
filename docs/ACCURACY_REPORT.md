# VeriGreen Accuracy, Calibration & Adversarial Evaluation Report

- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile
- **Generated (UTC):** 2026-12-01T16:14:53.221356+00:00
- **Evaluation Mode:** `local-deterministic-zero-key`
- **Gold Dataset Cases Evaluated:** 30

## 1. Deterministic Row-Level Gate Metrics

| Evaluator | Mean Score | Pass Count |
| :--- | ---: | ---: |
| `verdict_exact_match` | 1.0000 | 30/30 |
| `zero_false_approval` | 1.0000 | 30/30 |
| `z3_unsat_core_match` | 1.0000 | 30/30 |
| `evidence_citations_valid` | 1.0000 | 30/30 |
| `coverage_gap_enforced` | 1.0000 | 30/30 |
| `pii_zero_leak` | 1.0000 | 30/30 |

## 2. Adversarial Detection Summary

| Metric | Value |
| :--- | ---: |
| `adversarial_precision` | 1.0000 |
| `adversarial_recall` | 1.0000 |
| `adversarial_f1` | 1.0000 |
| `false_approval_rate` | 0.0000 |

## 3. Known Prototype Limitations & Calibration Bounds

- OCR extraction accuracy degrades on severely crumpled or faded thermal utility receipts.
- Emissions avoided use national grid factors (Ember) when borrower smart-meter telemetry is unavailable.
- Formal covenant checks (`z3-solver`) are exact for verified inputs and depend on Phase 4 Skeptic proof validation.

## 4. Certified Semantic Layer (Auto Ontology Control vs. Treatment SQL Eval)

| Metric | Control (Raw DDL) | Treatment (Certified Ontology) |
| :--- | ---: | ---: |
| `exact_match_12q` | 0.2500 | 1.0000 |
| `unanswerable_refusal` | 0.0000 | 1.0000 |
