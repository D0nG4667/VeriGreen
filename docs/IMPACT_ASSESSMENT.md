# VeriGreen SDG 12 Finance and Carbon Impact Assessment

- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile
- **Scope:** Quantified capital allocation efficiency, MSME unit economics, and carbon intensity methodology

## 1. Sovereign Capital Reallocation Impact

Before green capital can move safely into emerging MSMEs, lenders need clean market filters. Out of `231` sovereigns tracked across World Bank, IMF, UNEP SDG 12, and Ember open datasets, VeriGreen isolates `75` records into explicit anomaly or incomplete-series quarantine (`0.0` MECE conservation error). Among the `156` verified sovereigns, the 4-Quadrant capital matrix separates `37` Underserved Green Alpha markets (`18` in Africa) from `41` Green Leaders, `37` Brown Incumbents, and `41` Structural Priority sovereigns.

In Africa (`47` verified sovereigns), `0` markets sit in Green Leaders, while `18` sit in Underserved Green Alpha (`KEN` `87.96`, `UGA` `86.53`, `ETH` `84.89` post-quarantine top three resource-efficiency scores), alongside `4` Brown Incumbents and `25` Structural Priority economies. Repricing green working capital specifically toward Underserved Green Alpha channels finance directly where efficiency is verified and bank penetration lags (`48.93%` mean formal account ownership).

```mermaid
---
config:
  layout: elk
---
flowchart TD
    Pool@{ shape: rect, label: "231 Total Sovereigns Covered" }
    Quar@{ shape: hex, label: "75 Quarantined (Outliers or Incomplete)" }
    Ver@{ shape: rect, label: "156 Verified Sovereigns (MECE Sum = 0 Error)" }
    Alpha@{ shape: stadium, label: "37 Underserved Green Alpha (18 Africa)" }
    Lead@{ shape: stadium, label: "41 Green Leaders (0 Africa)" }
    Brown@{ shape: stadium, label: "37 Brown Incumbents (4 Africa)" }
    Struct@{ shape: stadium, label: "41 Structural Priority (25 Africa)" }

    Pool --> Quar
    Pool --> Ver
    Ver --> Alpha
    Ver --> Lead
    Ver --> Brown
    Ver --> Struct
```

## 2. MSME Unit Economics and Z3 Pricing Mechanics

VeriGreen ties working-capital discounts directly to verified SDG 12 efficiency without sacrificing lender solvency:

1. **Continuous Z3 Discount Schedule (`z3-solver`):** Verified SDG 12 scores below `55` fail eligibility; passing borrowers receive `int((green_score - 55.0) * 10)` bps, capped at `450` bps (`Conservative (P25)` score `68` earns `130` bps, `Base Case (P50)` score `75` earns `200` bps, and `Stretch (P75)` score `100` earns `450` bps).
2. **Risk and Solvency Guards:** Requested loan principal cannot exceed `3.0x` verified monthly revenue, monthly existing debt plus principal installment `(existing_debt + loan / 12)` cannot exceed `40%` of verified monthly revenue, energy expenditure cannot exceed `25%` of revenue, and effective APR cannot fall below `1300` bps (`13.00%`, representing `1050` bps bank cost of funds plus `250` bps minimum spread).
3. **Portfolio Benchmark (Four-Borrower Modelled Portfolio):** Across `USD 36,000` in simulated MSME working capital (`MSME-LAGOS-SOLAR` score `84` -> `290` bps, `MSME-NAIROBI-COLDCHAIN` score `81` -> `260` bps, `MSME-ACCRA-TEXTILE` score `68` -> `130` bps, `MSME-KAMPALA-MILL` score `74` -> `190` bps), principal-weighted green interest reductions save borrowers `USD 67.83/month` (`USD 813.96/year`) while preserving strict covenant solvency.

## 3. Avoided Emissions and Grid Intensity Method

VeriGreen reports physical impact strictly at its verified measurement boundary:

- **Direct Fuel Replacement Formula:** When clean solar or grid equipment replaces backup diesel generation, avoided combustion emissions equal `diesel_liters_replaced * 2.68 kgCO2e/L` (for example, `680` monthly liters across the simulated four-borrower portfolio avoid `1,822.4 kgCO2e/month`, or `21.87` tonnes CO2e/year).
- **Grid-Adjusted Electricity Context:** For verified grid kWh shifts, emission savings apply the borrower country's Ember electricity intensity factor (African verified baseline mean `391.01 gCO2e/kWh`), clearly flagged in every credit memo and impact card as grid-baseline rather than smart-meter telemetry when sub-metering is absent.

## 4. Verification Guarantees Across Every Dollar Disbursed

- **Pre-Loan Forensic Audit:** Every bill clears `SK_ARITH`, `SK_TARIFF`, `SK_REPLAY` (`pgvector` 72h perceptual check), `SK_PHYSICAL`, `SK_TEMPORAL`, and `SK_CLAIM_VS_ESG`, plus deterministic `MISSING_EVIDENCE` artifact completeness (`utility_bill`, `cashflow_3m`).
- **Post-Decision Cryptographic Chain:** Each approved, rejected, or quarantined underwriting event appends an immutable SHA-256 link over canonical ASCII JSON payloads, enabling instant third-party regulator audits via `verify_chain()`.
