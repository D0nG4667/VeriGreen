# VeriGreen Executive Project Proposal (10Alytics Global Hackathon 2026)

- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile
- **Track:** Track 2: Finance and UN Sustainable Development Goal 12 (Responsible Consumption and Production)
- **System Focus:** Proof-Verified Green Working Capital, Forensic Data Quarantine, and Formal Covenant Underwriting

## 1. Executive Summary

Commercial lenders and development finance institutions (DFIs) miss green small-business borrowers for two linked reasons: noisy macroeconomic and sustainability tables distort capital allocation toward paper incumbents, and manual greenwashing checks make small working-capital loans uneconomic to verify. VeriGreen resolves both bottlenecks in one verifiable loop. Across `231` sovereign records covering `8.20` billion people (`8,195,057,673`), VeriGreen enforces a mutually exclusive, collectively exhaustive (MECE) quarantine before capital triage, isolating `75` incomplete or outlier records and leaving `156` verified sovereigns with zero conservation error (`0.0`). Within that verified pool, `37` countries globally and `18` of `47` verified African countries fall into **Underserved Green Alpha**: high resource efficiency paired with low formal financial access (`48.93%` mean African adult account ownership across `391.01` gCO2e/kWh mean grid carbon intensity).

For individual MSME loans, VeriGreen splits document reading from financial governance. Vision and OCR extract utility bill usage and cashflow facts into bounded schemas, LightGBM and XGBoost score risk and SDG 12 resource efficiency off-context, a six-rule Adversarial Skeptic checks for forgery and replay fraud, and the Z3 formal SMT solver determines exact green interest rate discounts (bounded up to `450` bps while preserving bank cost of funds and minimum spread) before sealing every approval into a tamper-evident SHA-256 hash-chained PostgreSQL ledger.

## 2. End-to-End Decision Architecture

```mermaid
---
config:
  layout: elk
---
flowchart LR
    U@{ shape: stadium, label: "MSME Utility Bill and Voice Input" }
    G@{ shape: hex, label: "Phase 1 Input Guard and OCR Check" }
    E@{ shape: rect, label: "Phase 2 Investigator Receipt Extract" }
    M@{ shape: rect, label: "Phase 3 Dual-Axis ML and SHAP" }
    S@{ shape: diamond, label: "Phase 4 Skeptic + Coverage + Z3" }
    H@{ shape: hex, label: "Phase 5 HITL Consent and REA Hash Chain" }
    O@{ shape: cyl, label: "PostgreSQL pgvector + Certified Ontology" }

    U --> G --> E --> M --> S --> H --> O
```

## 3. Core Empirical Evidence Base

| Dimension | Verified Metric | Decision Implication |
| :--- | :--- | :--- |
| Sovereign Quarantine Pool | `156` verified, `75` quarantined (`231` total) | Prevents noisy macro series from inflating eligible green markets |
| Underserved Green Alpha | `37` global (`18` Africa of `47` verified) | Pinpoints immediate proof-verified working-capital priority markets |
| Axis 1 Financial Access (LightGBM) | StratifiedGroupKFold ROC-AUC `0.8682` to `0.8757` | UNEP and Ember features lift access prediction and lower Brier (`0.1576` to `0.1468`) |
| Axis 2 Resource Efficiency (XGBoost) | GroupKFold RMSE `24.0298` to `23.9995` | Standard CV RMSE drops `15.3284` to `14.0269` (`R2` `0.5871` to `0.6543`) |
| Adversarial Gold Suite (30 Cases) | `30/30` exact verdicts (`0.0000` false approvals) | Blocks forged utility totals, replay receipts, and missing evidence |
| Certified Ontology SQL (12 Questions) | Control `25.0%` vs. Treatment `100.0%` exact match | Guarantees reproducible portfolio queries and `100%` unanswerable refusal |

## 4. Known Scope Boundaries and Risks

- National macro baselines (`Ember` gCO2e/kWh and `UNEP` material productivity) benchmark grid and sector context and must not be mistaken for metered firm emissions when borrower telemetry is absent.
- Five restricted third-party microdata files remain gated as `AWAITING_MANUAL_DROPIN` until dropped into Bronze storage, so live panel metrics currently run strictly on verified public World Bank, IMF, UNEP, and Ember series.
- Formal `z3-solver` proofs guarantee exact mathematical compliance on verified inputs, making Phase 1 prompt-injection defense and Phase 4 Skeptic rules mandatory gates rather than optional steps.
- Hackathon deployments run in zero-login inline-metadata mode per [ADR-006](adr/ADR-006.md) for instant judging; commercial production hardening adds Better Auth (JWKS RBAC) and MinIO/S3 WORM binary proof storage per [ADR-009](adr/ADR-009.md) and [docs/PRODUCTION_SECURITY_STORAGE_PLAN.md](PRODUCTION_SECURITY_STORAGE_PLAN.md).
