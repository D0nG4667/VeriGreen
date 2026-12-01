# VeriGreen Dual-Axis ML Model Evaluation Report (v1.0 Audit & v2.0 Remediation)

- **Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile
- **Model Version Evaluated:** `verigreen-ml-v2.0` (`inclusion_model.joblib`, `efficiency_model.joblib`) benchmarked against `verigreen-ml-v1.0` and statistical baselines
- **Evaluation Date (UTC):** 2026-12-01
- **Data Source:** `data/gold/macro_green_finance_panel.parquet` (World Bank Findex, IMF FAS, World Bank WDI, UNEP DMC, Ember Electricity)
- **Scope Boundary:** This report evaluates VeriGreen's two classical tabular ML models only. End-to-end agentic, Adversarial Skeptic, Z3 covenant, and Certified Ontology SQL evaluations live separately in [docs/ACCURACY_REPORT.md](ACCURACY_REPORT.md).

---

## 1. Executive Summary

```text
EVALUATION: VeriGreen Dual-Axis ML v1.0 -> v2.0 Remediation
  Model A: Axis 1 Financial Access Classifier (LightGBM + Nested Group-CV Isotonic Ensemble)
  Model B: Axis 2 Resource-Efficiency Regressor (Anchored Causal Residual Huber XGBoost + Cold-Start XGB)

MODEL A (Axis 1 - Financial Readiness Probability, out-of-country 5-fold Group CV, n = 562, 158 countries)
  PRIMARY METRIC (pre-registered): Brier Score (lower is better; 95% country-cluster CI, 2,000 resamples)
  Majority-class floor          Brier 0.2308 (0.2134-0.2495) | PR-AUC 0.6345 | ECE 0.0000
  1D GDP-per-capita rule        Brier 0.1427 (0.1179-0.1684) | PR-AUC 0.9340 | ECE 0.0661
  Logistic Regression incumbent Brier 0.1401 (0.1134-0.1700) | PR-AUC 0.9307 | ECE 0.0500
  v1.0 LightGBM Raw (prior)     Brier 0.1468 (0.1149-0.1843) | PR-AUC 0.9244 | ECE 0.1054  [NO-GO]
  v2.0 LightGBM Isotonic OOF    Brier 0.1254 (0.1027-0.1493) | PR-AUC 0.9335 | ECE 0.0459  [PASSES ECE]
    Paired vs v1.0 Raw:         dBrier -0.0214 (-0.0384 to -0.0072, p = 0.0010 -> SIGNIFICANT WIN)
    Paired vs 1D GDP Rule:      dBrier -0.0173 (-0.0340 to -0.0018, p = 0.0330 -> SIGNIFICANT WIN)
    Paired vs LogReg Incumbent: dBrier -0.0147 (-0.0332 to +0.0026, p = 0.1040 -> directional win)

  REMAINING FLAGGED SLICES (v2.0 improved every slice, but macro grain still trails global mean):
    Africa (n=157, 47c)         PR-AUC 0.7804 (+5.5pp vs v1.0), Brier 0.1485, Recall 0.667
    Q1 Low GDP <$1,879 (n=141)  PR-AUC 0.5220 (+2.9pp), Brier 0.1617 (-16%), Recall 0.487
    Q2 GDP $1.9K-$5.8K (n=140)  PR-AUC 0.7256 (+6.1pp), Brier 0.1973 (now beats global floor 0.2308)
    <50% Grid Access (n=78)     PR-AUC 0.6649 (+15.5pp), Brier 0.1051, Recall 0.357
    High Gender Gap (n=137)     Brier  0.1933 (-18% vs v1.0), PR-AUC 0.7598, ECE 0.1307
    2022 Wave (n=16)            Small-sample noise (n < 30; excluded from gating)

  RECOMMENDATION (Model A v2.0): CONDITIONAL GO (Advisory Score Only).
    Passes calibration (ECE 0.0459 <= 0.05), significantly beats v1.0 (p = 0.001) and 1D GDP
    rule (p = 0.033), and preserves exact TreeSHAP additivity (9.77e-15). Gated on keeping
    access_prob strictly advisory (never a Z3 hard-reject rule) until borrower microdata lands.

MODEL B (Axis 2 - Resource-Efficiency Score 0-100, feeds Z3 green_score >= 55 & 10 bps/pt APR discount)
  PRIMARY METRIC (pre-registered): MAE & RMSE (score points; 1 pt error -> 7 bps APR error in scorer.py)
  [Regime 1: Causal Panel GroupKFold, unseen countries with t-1 telemetry, n = 2,191, 212 countries]
    v1.0 Unanchored XGB (prior) MAE 19.03 (17.24-20.93) | RMSE 24.00 | R2 -0.0121 | ~133.2 bps [NO-GO]
    Persistence (y_{t-1})       MAE  1.99 (1.78-2.21)   | RMSE  3.52 | R2  0.9782 |  ~14.0 bps
    v2.0 Anchored Residual XGB  MAE  1.96 (1.76-2.16)   | RMSE  3.38 | R2  0.9799 |  ~13.7 bps [PASSES]
    Paired vs Persistence:      dRMSE -0.1351 (-0.1709 to -0.0988, p < 0.0005), Bias -0.07 vs -0.52
  [Regime 2: Strict Temporal Holdout 2023-2025, n = 495, 210 countries (flagged underpowered < 500)]
    1-Step Persistence          MAE  1.75 | RMSE  3.10 | R2 0.9830 | Bias -0.75 | ~12.3 bps
    v2.0 Anchored Residual 1st  MAE  1.68 | RMSE  2.94 | R2 0.9847 | Bias -0.30 | ~11.7 bps [BEATS]
      Paired vs 1-Step Persist: dMAE -0.0743 (p = 0.0160), dRMSE -0.1624 (p < 0.0005)
    Frozen-2022 Persistence     MAE  2.93 | RMSE  4.88 | R2 0.9579 | Bias -1.53 | ~20.5 bps
    v2.0 Anchored Residual Frz  MAE  2.70 | RMSE  4.53 | R2 0.9637 | Bias -1.03 | ~18.9 bps [BEATS]
  [Regime 3: True Cold-Start Unseen Territory (ZERO Ember history, 12 non-leaking feats, n = 2,403)]
    Mean predictor floor        MAE 20.22 | RMSE 23.98 | R2 -0.0103
    v2.0 Cold-Start Reg XGB     MAE 18.92 | RMSE 23.32 | R2 +0.0446 (dMAE -1.30 vs Mean, p = 0.005)

  LIVE RUNTIME RECONCILIATION (213 Ember Sovereigns, strictly causal anchor_year < obs_year, non-OOS):
    v1.0: mean discrepancy 12.12 pts, 43.2% > 10 pts (Kenya -34.4 pts vs Ember, South Africa +12.9 pts)
    v2.0: 212 anchored (mean 0.85 pts, 0.5% > 10 pts; Kenya +0.87, ZAF -1.07) + 1 stale (ESH -> cold-start)

  RECOMMENDATION (Model B v2.0): GO (Anchored Causal Residual Path) / CONDITIONAL (Cold-Start Fallback).
    v2.0 efficiency_model.joblib beats Persistence significantly on RMSE (p < 0.0005) and 1-step
    holdout MAE (p = 0.016), beats Frozen-2022 Persistence (MAE 2.70 vs 2.93), cuts asymmetric
    fossil/clean grid bias by 98% (+20.97 -> +0.36; -26.28 -> -0.51), and preserves TreeSHAP
    additivity (1.09e-6 < 1e-4). Cold-start path is restricted to unobserved or >4y-stale territories.
```

---

## 2. Pre-Registered Inputs, Primary Metrics & Shipping Criteria

All evaluation criteria, baselines, and shipping gates below were locked before evaluating v1.0 and applied unchanged to v2.0.

| Input Item | Model A: Axis 1 (`inclusion_model.joblib`) | Model B: Axis 2 (`efficiency_model.joblib`) |
| :--- | :--- | :--- |
| **Task Type** | Binary probabilistic classification (`source_baseline_findex_account_pct >= 50.0`) | Continuous regression (`clip(100 - ext_ember_gco2_per_kwh / 10, 0, 100)`) |
| **Business Decision Driven** | Feeds `macro_access_prob` into `blended_access = clip(0.85 * p + bonus, 0.01, 0.99)` for Financial Readiness display and sovereign quadrant triage (`scorer.py`). Does not gate Z3 approval. | Feeds `macro_green_score` at `70%` weight into `blended_green = clip(0.7 * score + 0.3 * borrower_green + switch_boost, 0, 100)`, which directly gates Z3 covenant `RULE_SDG12_MIN_GREEN_SCORE_55` and the `10 bps/pt` green APR discount (capped at `450 bps`). |
| **Error Asymmetry** | *Assumption (not yet formally priced by credit committee):* Roughly `1.5:1` FP:FN cost ratio. Overestimating readiness misroutes capital away from underserved regions; uncalibrated probabilities mislead borrowers and officers. | *Derived from Z3 pricing rules + assumption (`2:1` over-prediction penalty):* Every `+10 pt` error shifts `blended_green` by `+7.0 pts` (`70 bps` APR). Over-prediction subsidizes fossil-heavy grids (net-interest-margin loss + greenwashing risk); under-prediction unfairly denies clean-grid MSMEs. |
| **Evaluation Dataset & Anti-Leakage Audit** | Exact Findex wave rows (`n = 562`, `158` countries, waves `2014, 2017, 2021, 2022, 2024`). Disjoint 5-fold `StratifiedGroupKFold` by `iso3` plus `2024` temporal holdout (`n = 139`, flagged `< 500`). Zero target-derived columns (`assert_no_target_leakage`). | Exact-year Ember rows (`n = 2,403`, `212` countries, `2014-2025`; lagged transition rows `n = 2,191`). Strict causal lag assertion (`lag1_year < year` on every row) plus `AXIS2_FORBIDDEN_LEAKAGE_COLS` (still blocking `ext_ember_gco2_per_kwh`, `ext_ember_renewables_share_pct`, `wb_renewable_energy_pct`, and all quadrant/composite labels). Temporal holdout `2023-2025` (`n = 495`, flagged `< 500`). |
| **Incumbents Replaced** | (1) Majority-class floor, (2) 1D `log(GDP/cap)` logistic rule, (3) 14-feature `LogisticRegression` incumbent, (4) Core-only LightGBM, (5) `verigreen-ml-v1.0` raw LightGBM, (6) Historical Findex persistence (2024 holdout). | (1) Mean and Median floors, (2) 12-feature `Ridge` incumbent, (3) `verigreen-ml-v1.0` unanchored XGBoost, (4) Observed Ember Persistence (`y_{t-1}` and Frozen-2022 `country_prior_fallback`). |
| **Class Balance / Target Distribution** | `63.88%` positive (`359` pos / `203` neg) globally; inverted in target markets (`36.31%` in Africa, `28.37%` in Q1 low-GDP). | Mean `54.60`, SD `23.86`, Median `50.00`, IQR `[36.11, 74.14]`, Range `[0.00, 100.00]`. |
| **Pre-Registered Primary Metric** | **Brier Score** (out-of-country Group CV), paired with ECE-10, PR-AUC, ROC-AUC, and MCC. | **MAE** and **RMSE** (plus `RMSE/MAE` outlier ratio and implied APR pricing MAE `= 7 * MAE bps`). |
| **Pre-Registered Shipping Bar** | (1) Beat Majority floor and incumbents on Brier (`2,000` country-cluster resamples); (2) `ECE <= 0.05`; (3) Every flagged slice (`n >= 30`, `> 10pp` drop) has an explicit mitigation or accepted-risk gate. | (1) Tracked sovereigns: beat Persistence on MAE/RMSE with exact TreeSHAP; (2) Unseen cold-start countries: beat Mean floor with positive `R^2 > 0`; (3) Eliminate systematic coal/clean directional bias. |

> **Statistical Power & Uncertainty Protocol:** Because panel rows repeat by country across years, all 95% confidence intervals and paired hypothesis tests use **2,000 country-cluster (`iso3`) bootstrap resamples**. Temporal holdouts (`n = 139` for Axis 1 `2024`; `n = 495` for Axis 2 `2023-2025`) fall below `n = 500` and are explicitly flagged as underpowered.

---

## 3. Model A Evaluation: Axis 1 Financial Access Classifier (`inclusion_model.joblib`)

### 3.1 v1.0 Diagnosis vs v2.0 Remediation (5-Fold `StratifiedGroupKFold`, `n = 562`, `158` Countries)

In `v1.0`, uncalibrated LightGBM produced severe tail overconfidence (`ECE = 0.1054`, `MCE = 0.3768`), causing it to lose on Brier Score to both `LogisticRegression` (`0.1468` vs `0.1401`) and a 1-feature GDP rule (`0.1427`). In `v2.0`, wrapping `LGBMClassifier` inside nested group-CV `CalibratedClassifierCV(..., method="isotonic", cv=StratifiedGroupKFold(3), ensemble=True)` cuts Brier significantly (`p = 0.0010`), cuts `ECE` by `56.5%` to `0.0459` (passing the `<= 0.05` gate), and lifts discrimination (`ROC-AUC 0.8937`, `MCC 0.6341`) while retaining exact `< 1e-14` TreeSHAP additivity on the base LightGBM tree margins.

| Model | Primary: Brier Score (95% CI) | ECE-10 (95% CI) | PR-AUC (95% CI) | ROC-AUC (95% CI) | F1 @ 0.50 | MCC (95% CI) |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| Majority-class floor | `0.2308` (`0.2134-0.2495`) | `0.0000` (`0.0013-0.0737`) | `0.6345` (`0.5587-0.7097`) | `0.4922` (`0.4139-0.5716`) | `0.7796` | `0.0000` (`0.0000-0.0000`) |
| 1D `log(GDP/cap)` rule | `0.1427` (`0.1179-0.1684`) | `0.0661` (`0.0462-0.1151`) | `0.9340` (`0.9011-0.9601`) | `0.8737` (`0.8333-0.9111`) | `0.8324` | `0.5123` (`0.3983-0.6201`) |
| `LogisticRegression` (14f, incumbent) | `0.1401` (`0.1134-0.1700`) | `0.0500` (`0.0350-0.0976`) | `0.9307` (`0.8921-0.9586`) | `0.8750` (`0.8303-0.9138`) | `0.8286` | `0.5473` (`0.4575-0.6318`) |
| v1.0 Core-only LightGBM (7f) | `0.1576` (`0.1249-0.1936`) | `0.1143` (`0.0830-0.1609`) | `0.9230` (`0.8854-0.9523`) | `0.8682` (`0.8235-0.9073`) | `0.8364` | `0.5504` (`0.4529-0.6397`) |
| v1.0 Enriched LightGBM Raw (prior) | `0.1468` (`0.1149-0.1843`) | `0.1054` (`0.0793-0.1523`) | `0.9244` (`0.8827-0.9555`) | `0.8757` (`0.8321-0.9137`) | `0.8603` | `0.6086` (`0.5112-0.6963`) |
| v2.0 Core-only LightGBM + Isotonic | `0.1325` (OOF calibrated) | `0.0393` | `0.9275` | `0.8832` | `0.8511` | `0.5940` |
| **v2.0 Enriched LightGBM + Isotonic (shipped)** | **`0.1254`** (`0.1027-0.1493`) | **`0.0459`** (`0.0352-0.0891`) | **`0.9335`** (`0.8904-0.9647`) | **`0.8937`** (`0.8535-0.9286`) | **`0.8709`** | **`0.6341`** (`0.5440-0.7169`) |

#### Paired Country-Cluster Bootstrap Significance Tests (2,000 Resamples)

| Comparison (Candidate minus Baseline) | Delta Brier (95% CI) | Brier `p`-value | Delta PR-AUC (95% CI) | PR-AUC `p`-value | Interpretation |
| :--- | :--- | ---: | :--- | ---: | :--- |
| v2.0 Isotonic vs Majority floor | `-0.1054` (`-0.1279` to `-0.0816`) | `< 0.0005` | `+0.2990` (`+0.2303` to `+0.3672`) | `< 0.0005` | Large, significant lift over floor. |
| **v2.0 Isotonic vs v1.0 Raw LightGBM** | **`-0.0214`** (`-0.0384` to `-0.0072`) | **`0.0010`** | `+0.0091` | `0.1800` | **Significant Brier & calibration improvement over v1.0.** |
| v2.0 Isotonic vs 1D GDP rule | `-0.0173` (`-0.0340` to `-0.0018`) | `0.0330` | `-0.0005` (`-0.0230` to `+0.0188`) | `0.9500` | Significant Brier win (`p = 0.033`). |
| v2.0 Isotonic vs `LogisticRegression` | `-0.0147` (`-0.0332` to `+0.0026`) | `0.1040` | `+0.0028` (`-0.0201` to `+0.0253`) | `0.7900` | Directionally superior (`-0.0147` Brier, `+0.087` MCC), though CI crosses zero at `n = 562`. |
| v2.0 Isotonic vs v1.0 Core LightGBM | `-0.0322` (`-0.0500` to `-0.0155`) | `< 0.0005` | `+0.0105` (`-0.0096` to `+0.0278`) | `0.2270` | Significant combined lift from calibration + external features. |

#### Forward-in-Time Holdout Check (Train `<= 2022` `n = 423`, Test `2024` Wave `n = 139`, Underpowered `< 500`)

| Model (2024 Wave Holdout, `n = 139`, 139 countries) | Brier Score (95% CI) | ECE-10 | PR-AUC (95% CI) | ROC-AUC | MCC |
| :--- | :--- | ---: | :--- | ---: | ---: |
| Majority-class floor | `0.2062` (`0.1934-0.2177`) | `0.2027` | `0.7914` (`0.7266-0.8633`) | `0.5000` | `0.0000` |
| Observed Findex Persistence (`<= 2022` prior) | `0.1041` (`0.0867-0.1234`) | `0.1834` | `0.9886` (`0.9756-0.9977`) | `0.9599` | `0.6646` |
| `LogisticRegression` (14f) | `0.1383` (`0.1046-0.1746`) | `0.0935` | `0.9582` (`0.9324-0.9784`) | `0.8339` | `0.3028` |
| v1.0 LightGBM Raw | `0.1177` (`0.0766-0.1639`) | `0.1061` | `0.9766` (`0.9577-0.9908`) | `0.9125` | `0.5987` |
| **v2.0 LightGBM + Isotonic (Strict `Train <= 2022 -> Test 2024`)** | **`0.1239`** | **`0.1302`** | `0.9749` | `0.9041` | `0.5641` |

> **Honest temporal drift disclosure (underpowered `n = 139 < 500`):** Global `>= 50%` account prevalence jumped from `52%` (2014) to `79%` (2024). Because non-parametric isotonic curves fit on `2014-2022` prevalence (`59.1%`) do not extrapolate base-rate shifts automatically, strict OOT `2024` calibration degrades (`ECE 0.1302`, `Brier 0.1239` vs `v1.0 Raw` `0.1177`), whereas cross-sectional Group-CV on the `2024` wave reaches `ECE 0.0670` (Section 3.3). This proves that recalibrating after every triennial Global Findex wave is a mandatory operational guardrail.

### 3.2 Calibration Analysis & Reliability Diagram (Axis 1: v1.0 Raw vs v2.0 Isotonic)

```mermaid
---
config:
  theme: neutral
---
xychart-beta
    title "Axis 1 Reliability Diagram (v1.0 Raw vs v2.0 Isotonic OOF Calibration)"
    x-axis ["0.05", "0.15", "0.25", "0.35", "0.45", "0.55", "0.65", "0.75", "0.85", "0.95"]
    y-axis "Observed Positive Fraction" 0.0 --> 1.0
    line "Perfect Calibration" [0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95]
    line "v1.0 Raw LightGBM (ECE 0.1054)" [0.177, 0.231, 0.222, 0.500, 0.550, 0.929, 0.500, 0.724, 0.750, 0.897]
    line "v2.0 Isotonic OOF (ECE 0.0459)" [0.080, 0.150, 0.175, 0.239, 0.520, 0.622, 0.727, 0.745, 0.922, 0.962]
```

| Probability Decile | v1.0 Count | v1.0 Pred | v1.0 Obs | v1.0 Gap | v2.0 Count | v2.0 Pred | v2.0 Obs | v2.0 Gap |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `[0.0, 0.1)` | 113 | `0.0292` | `0.1770` | `0.1478` | 25 | `0.0486` | `0.0800` | `0.0314` |
| `[0.1, 0.2)` | 39 | `0.1517` | `0.2308` | `0.0791` | 40 | `0.1502` | `0.1500` | `0.0002` |
| `[0.2, 0.3)` | 18 | `0.2471` | `0.2222` | `0.0249` | 57 | `0.2529` | `0.1754` | `0.0775` |
| `[0.3, 0.4)` | 8 | `0.3671` | `0.5000` | `0.1329` | 46 | `0.3550` | `0.2391` | `0.1159` |
| `[0.4, 0.5)` | 20 | `0.4484` | `0.5500` | `0.1016` | 25 | `0.4402` | `0.5200` | `0.0798` |
| `[0.5, 0.6)` | 14 | `0.5518` | `0.9286` | `0.3768` | 45 | `0.5550` | `0.6222` | `0.0672` |
| `[0.6, 0.7)` | 16 | `0.6483` | `0.5000` | `0.1483` | 44 | `0.6527` | `0.7273` | `0.0746` |
| `[0.7, 0.8)` | 29 | `0.7554` | `0.7241` | `0.0312` | 47 | `0.7560` | `0.7447` | `0.0113` |
| `[0.8, 0.9)` | 32 | `0.8586` | `0.7500` | `0.1086` | 51 | `0.8466` | `0.9216` | `0.0750` |
| `[0.9, 1.0]` | 273 | `0.9850` | `0.8974` | `0.0875` | 182 | `0.9758` | `0.9615` | `0.0143` |
| **Summary** | **562** | **ECE `0.1054`** | **MCE `0.3768`** | **FAIL** | **562** | **ECE `0.0459`** | **MCE `0.1159`** | **PASS** |

### 3.3 Slice-Level Error Analysis & Equity Audit (Axis 1 `v2.0` vs `v1.0`, Overall `v2.0`: Brier `0.1254`, PR-AUC `0.9335`, F1 `0.871`, Recall `0.883`)

| Dimension | Slice | Rows (Countries) | v1.0 Brier | v2.0 Brier | v2.0 ECE | v1.0 PR-AUC | v2.0 PR-AUC | v2.0 F1 | v2.0 Recall | Status & Required Mitigation |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Region | **Africa** | 157 (47) | `0.1581` | `0.1485` | `0.0962` | `0.7256` | **`0.7804`** | `0.731` | `0.667` | **FLAGGED (-15.3pp PR, -21.6pp Rec):** Improved `+5.5pp` PR in v2.0; mitigate by keeping advisory-only and onboarding borrower mobile-money microdata. |
| Region | Non-Africa | 405 (111) | `0.1424` | `0.1164` | `0.0364` | `0.9438` | `0.9506` | `0.894` | `0.924` | Passes all bars. |
| GDP Quartile | **Q1 Low (`<$1,879`)** | 141 (46) | `0.1922` | `0.1617` | `0.0928` | `0.4928` | `0.5220` | `0.576` | `0.487` | **FLAGGED (-41.2pp PR, -39.6pp Rec):** Brier cut `-16%`, F1 `+6.9pp`; mobile-money leaps remain unobserved in macro GDP/ATM features. |
| GDP Quartile | **Q2 Lower-Mid (`$1.9K-$5.8K`)** | 140 (48) | `0.2366` | **`0.1973`** | `0.0929` | `0.6642` | **`0.7256`** | `0.682` | `0.721` | **FLAGGED (-20.8pp PR):** No longer worse than global floor (`0.2308`), ECE cut in half (`0.197 -> 0.093`). |
| GDP Quartile | Q3 Upper-Mid (`$5.8K-$18.0K`) | 140 (49) | `0.1592` | `0.1418` | `0.1245` | `0.8496` | `0.8736` | `0.900` | `0.958` | Accepted risk (near-constant `84%` positive rate). |
| GDP Quartile | Q4 High (`>=$18.0K`) | 141 (41) | `0.0000` | `0.0014` | `0.0221` | n/a | n/a | `1.000` | `1.000` | Single-class saturated slice. |
| Grid Access | **`<50%` grid access** | 78 (30) | `0.1230` | `0.1051` | `0.0823` | `0.5097` | **`0.6649`** | `0.500` | `0.357` | **FLAGGED (-26.9pp PR, -52.6pp Rec):** PR-AUC jumped `+15.5pp`, but low recall requires verified cashflow evidence instead of macro priors. |
| Grid Access | **`50-90%` grid access** | 82 (39) | `0.2154` | `0.1958` | `0.1737` | `0.6865` | `0.7233` | `0.740` | `0.711` | **FLAGGED (Brier +0.070 above overall):** Mitigated via advisory-only gating. |
| Grid Access | `>=90%` grid access | 398 (115) | `0.1380` | `0.1145` | `0.0338` | `0.9467` | `0.9527` | `0.898` | `0.931` | Passes all bars. |
| Survey Wave | 2024 Wave | 139 (139) | `0.1501` | `0.1225` | `0.0670` | `0.9501` | `0.9592` | `0.893` | `0.909` | ECE halved (`0.131 -> 0.067`). |
| Survey Wave | 2022 Off-Cycle Wave | 16 (16) | `0.2914` | n/a | n/a | `0.3388` | n/a | n/a | n/a | Small-sample noise (`n = 16 < 30`, excluded). |
| **Equity Audit** | **High Gender Gap (`>=5pp` female lag)** | 137 (67) | `0.2347` | **`0.1933`** | `0.1307` | `0.7366` | `0.7598` | `0.643` | `0.673` | **FLAGGED EQUITY GAP:** Brier dropped `-17.6%`, still `1.84x` worse than low-gap markets (`0.1051`); `access_prob` must never auto-decline women-led MSMEs. |
| **Equity Audit** | Low/No Gender Gap (`<5pp`) | 417 (138) | `0.1207` | `0.1051` | `0.0568` | `0.9512` | `0.9547` | `0.914` | `0.921` | Reference benchmark slice. |

---

## 4. Model B Evaluation: Axis 2 Resource-Efficiency Model (`efficiency_model.joblib`)

### 4.1 Why v1.0 Failed and How v2.0 Solves It Without Leakage

In `v1.0`, `efficiency_model.joblib` tried to predict sovereign electricity grid carbon intensity (`100 - gCO2/kWh / 10`) purely from static macro indicators (GDP, ATMs, bank branches, population) while ignoring a country's prior-year grid infrastructure. Because geology and grid generation assets (Kenya's geothermal/hydro vs South Africa's coal) are weakly correlated with banking depth, `v1.0` got `R^2 = -0.0121` on `GroupKFold`, lost to Ember persistence by `+9.58` points on `2023-2025` holdout (`MAE 12.50` vs `2.93`), and distorted Kenya by `-34.4` points in live `scorer.py`.

In `v2.0`, `efficiency_model.joblib` uses a **two-path financial panel architecture** with zero contemporaneous leakage (`AXIS2_FORBIDDEN_LEAKAGE_COLS` stays 100% locked, and `_build_axis2_causal_panel` enforces `lag1_year < year` via runtime assertion):

1. **Primary Path (`anchored_causal_residual` for all `212+` Ember-tracked sovereigns):** Anchors on the country's strictly historical prior-year Ember score (`lag1_efficiency_score`) and trains a regularized Huber-loss `XGBRegressor` (`objective="reg:pseudohubererror"`, `huber_slope=2.5`, `max_depth=3`, `min_child_weight=20`, `reg_alpha=2.0`, `reg_lambda=10.0`) on 17 strictly causal features (12 allowed macro features + 5 prior-year `t-1`/`t-2` grid state and momentum lags) to predict the annual efficiency transition delta `y_t - y_{t-1}`.
2. **Cold-Start Fallback (`cold_start_macro_xgb` strictly for unobserved territories lacking Ember data):** Strongly regularized `XGBRegressor` (`max_depth=3`, `min_child_weight=30`, `reg_alpha=5.0`, `reg_lambda=25.0`) trained on the 12 non-Ember features alone.

### 4.2 Regime 1: Causal Panel 5-Fold `GroupKFold` (`n = 2,191`, `212` Held-Out Countries with `t-1` Telemetry)

| Model | Primary: MAE (95% CI) | RMSE (95% CI) | RMSE / MAE Ratio | R2 | Mean Signed Bias | Implied APR MAE (`7 * MAE`) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| v1.0 Unanchored XGBoost (prior, `n = 2,403`) | `19.03` (`17.24-20.93`) | `24.00` (`22.25-25.73`) | `1.26` | `-0.0121` | `+0.28` | `133.2 bps` |
| Persistence Incumbent (`y_hat = y_{t-1}`) | `1.99` (`1.78-2.21`) | `3.52` (`3.10-3.97`) | `1.76` | `+0.9782` | `-0.52` | `14.0 bps` |
| v2.0 Core + Causal Lags Huber XGBoost (13f) | `1.96` | `3.39` | `1.73` | `+0.9798` | `-0.08` | `13.7 bps` |
| **v2.0 Anchored Causal Residual Huber XGBoost (17f, shipped)** | **`1.96`** (`1.76-2.16`) | **`3.38`** (`2.97-3.84`) | `1.73` | **`+0.9799`** | **`-0.07`** | **`13.7 bps`** |

- **Paired Country-Cluster Bootstrap vs Persistence (2,000 resamples):**
  - `dRMSE = -0.1351` (`95% CI -0.1709 to -0.0988`, **`p < 0.0005`** -> statistically significant tail-error reduction).
  - `dMAE = -0.0339` (`95% CI -0.0728 to +0.0070`, `p = 0.1000` -> directional MAE improvement).
  - **Systematic Decarbonization Lag Bias:** Cut by **`85.7%`** (`-0.52` pts/yr in Persistence -> `-0.07` pts/yr in `v2.0`).
  - **Note on `RMSE/MAE = 1.73` (`> 1.5`):** Driven by rare discrete grid shocks (hydro drought years or new large geothermal/nuclear plants commissioning in a single year), where Huber loss still trims tail RMSE by `3.8%` vs Persistence.

### 4.3 Regime 2: Strict Temporal Holdout (`2023-2025`, `n = 495`, `210` Countries, Underpowered `< 500`)

| Model (`2023-2025` Holdout, `n = 495` - Underpowered `< 500`) | MAE | RMSE | R2 | Mean Signed Bias | Implied APR MAE | Paired vs Persistence |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Mean predictor floor | `20.28` | `24.26` | `-0.0410` | `0.00` | `142.0 bps` | Baseline floor |
| v1.0 Unanchored XGBoost (prior) | `12.50` | `15.76` | `+0.5608` | `+0.41` | `87.5 bps` | `+9.58` pts WORSE (`p < 0.0001`) |
| 1-Step Persistence (`y_{t-1}`) | `1.75` | `3.10` | `+0.9830` | `-0.75` | `12.3 bps` | Incumbent (1-step) |
| **v2.0 Anchored Causal Residual (1-Step)** | **`1.68`** | **`2.94`** | **`+0.9847`** | **`-0.30`** | **`11.7 bps`** | **`dMAE -0.074 (p = 0.016)`, `dRMSE -0.162 (p < 0.0005)`** |
| Frozen-2022 Persistence (`country_prior_fallback`) | `2.93` | `4.88` | `+0.9579` | `-1.53` | `20.5 bps` | Incumbent (multi-step) |
| **v2.0 Anchored Residual (Frozen-2022 Ember Anchor)** | **`2.70`** | **`4.53`** | **`+0.9637`** | **`-1.03`** | **`18.9 bps`** | Single-step residual from frozen `<= 2022` Ember lags + observed macro covariates; beats persistence on MAE, RMSE, R2, Bias |

### 4.4 Regime 3: Cold-Start Unseen Territory Fallback (Zero Ember History, `GroupKFold`, `n = 2,403`, `212` Countries)

| Model (Strictly 12 Non-Ember Features, ZERO Lags) | MAE | RMSE | R2 | Paired vs Mean Floor |
| :--- | ---: | ---: | ---: | :--- |
| Mean predictor floor | `20.22` | `23.98` | `-0.0103` | Floor |
| `Ridge` incumbent | `20.65` | `25.09` | `-0.1063` | Worse than floor |
| v1.0 Unregularized XGBoost (prior) | `19.03` | `24.00` | `-0.0121` | `dMAE -1.19` (`p = 0.109`, NOT significant) |
| **v2.0 Regularized Cold-Start XGBoost (`cold_start_pipeline`)** | **`18.92`** | **`23.32`** | **`+0.0446`** | **`dMAE -1.30` (`95% CI -2.28 to -0.35`, `p = 0.0050`)** |

> **Cold-start honesty gate:** Although `v2.0` flips unseen-country `R^2` positive (`+0.0446`) and significantly beats the Mean floor on MAE (`p = 0.005`), an `18.92`-point MAE (`~132 bps`) is still high. In `scorer.py`, `cold_start_pipeline` is therefore restricted strictly to territories completely absent from Ember (`0` of our 213 tracked sovereigns) and tagged `"axis2_scoring_path": "cold_start_macro_xgb"` for manual underwriting review.

### 4.5 Slice-Level Error Analysis (Axis 2 `v1.0` vs `v2.0` Anchored Causal Residual, `n = 2,191`)

| Dimension | Slice | Rows | v1.0 MAE | v1.0 Bias | **v2.0 MAE** | **v2.0 RMSE** | **v2.0 Bias** | **v2.0 APR MAE** | Persist MAE | Status |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Region | **Africa** | 542 | `23.19` | `-1.13` | **`2.04`** | `3.40` | **`-0.01`** | `14.3 bps` | `2.01` | Resolved (`-91%` MAE, near-zero bias) |
| Region | Non-Africa | 1,649 | `17.66` | `+0.75` | **`1.93`** | `3.38` | `-0.10` | `13.5 bps` | `1.99` | Beats persistence |
| GDP Quartile | **Q1 Low** | 515 | `24.54` | `-1.54` | **`2.22`** | `3.67` | **`-0.00`** | `15.6 bps` | `2.18` | Resolved (`-91%` MAE, zero bias) |
| GDP Quartile | Q2 Lower-Mid | 514 | `19.29` | `+0.18` | `2.14` | `3.50` | `-0.04` | `15.0 bps` | `2.14` | Parity with persistence |
| GDP Quartile | Q3 Upper-Mid | 514 | `16.15` | `-0.71` | `2.04` | `3.17` | `-0.20` | `14.3 bps` | `2.11` | Beats persistence |
| GDP Quartile | Q4 High | 515 | `16.99` | `+2.73` | `1.31` | `2.03` | `-0.05` | `9.2 bps` | `1.43` | Beats persistence |
| Grid Access | **`<50%` grid** | 258 | `27.13` | `-4.26` | **`2.32`** | `3.80` | `-0.13` | `16.2 bps` | `2.26` | Resolved (`-91%` MAE) |
| Grid Access | `50-90%` grid | 328 | `20.58` | `+3.86` | `2.27` | `3.75` | `+0.11` | `15.9 bps` | `2.27` | Parity with persistence |
| Grid Access | `>=90%` grid | 1,501 | `17.36` | `+0.29` | `1.79` | `2.88` | `-0.10` | `12.5 bps` | `1.85` | Beats persistence |
| **Target Regime** | **Coal/Fossil (`<40`)** | 716 | `21.25` | **`+20.97`** | **`1.27`** | `2.77` | **`+0.36`** | **`8.9 bps`** | `1.19` | **Asymmetric over-prediction bias cut `-98.3%`** |
| **Target Regime** | Mixed (`40-70`) | 835 | `11.03` | `+2.26` | `2.52` | `3.90` | `-0.11` | `17.7 bps` | `2.62` | Beats persistence |
| **Target Regime** | **Clean/Hydro (`>=70`)** | 640 | `26.93` | **`-26.28`** | **`2.00`** | `3.28` | **`-0.51`** | **`14.0 bps`** | `2.07` | **Asymmetric under-prediction bias cut `-98.1%`** |

### 4.6 Live `scorer.py` Runtime Reconciliation Audit (`n = 213` Ember Sovereigns, Non-OOS)

To verify live production alignment (separate from true out-of-sample generalization in Sections 4.2 and 4.3, because the shipped full-fit `efficiency_model.joblib` was trained through 2025), we ran `score_applicant_off_context()` across all 213 sovereigns with observed Ember data using **strictly prior-year anchors (`axis2_anchor_year < latest_year`)** and a **4-year recency cap**:

- **212 of 213 sovereigns** resolve cleanly via `anchored_causal_residual` (`mean |diff| = 0.85` pts, `p90 = 1.93` pts, `max = 15.12` pts, **`0.5%` exceeding `10` pts** vs `43.2%` in `v1.0`), and **213 of 213** surface balanced `financial_access` + `resource_efficiency` drivers in `top_5_shap_drivers`.
- **1 of 213 sovereigns (`ESH`, Western Sahara)** has only a 16-year-stale `2009` Ember observation and is automatically gated to `cold_start_macro_xgb` (`axis2_anchor_year = None`).

| African Showcase Country | Observed Latest Ember Score (`100 - CI/10`) | v1.0 `joblib` Prediction (Error) | **v2.0 `joblib` Prediction (Prior-Year Anchor + Delta)** | **v2.0 Diff vs Latest Ember** | v2.0 Calibrated `access_prob` |
| :--- | ---: | :--- | :--- | ---: | ---: |
| **Kenya (`KEN`, 2025)** | `90.46` | `56.04` (`-34.42`) | **`91.33`** (`2024: 91.48 - 0.14`) | **`+0.87`** | `0.6975` |
| **Uganda (`UGA`, 2025)** | `94.15` | `67.76` (`-26.39`) | **`94.02`** (`2024: 94.15 - 0.13`) | **`-0.13`** | `0.7802` |
| **Ethiopia (`ETH`, 2025)** | `97.69` | `74.65` (`-23.04`) | **`97.54`** (`2024: 97.66 - 0.12`) | **`-0.15`** | `0.4498` |
| **Nigeria (`NGA`, 2025)** | `54.43` | `48.91` (`-5.52`) | **`50.60`** (`2024: 50.43 + 0.17`) | **`-3.83`** | `0.6715` |
| **Ghana (`GHA`, 2025)** | `53.11` | `58.41` (`+5.30`) | **`53.70`** (`2024: 53.11 + 0.59`) | **`+0.59`** | `0.6814` |
| **South Africa (`ZAF`, 2025)** | `30.07` | `42.99` (`+12.92`) | **`29.00`** (`2024: 28.26 + 0.74`) | **`-1.07`** | `0.7716` |
| **Western Sahara (`ESH`, 2025)** | `33.33` (`2009` stale) | n/a | **`46.38`** (`cold_start_macro_xgb`, `anchor = None`) | Gated as stale (`> 4y`) | `0.5000` |

---

## 5. Remaining Known Limitations & Operational Guardrails

| # | Limitation | Evidence | Enforced Operational Guardrail |
| :--- | :--- | :--- | :--- |
| **1** | **Macro-to-Micro Grain Ceiling** | Both models train on open country-year panels (`gated_microdata_present: false`); borrower-specific solar and energy intensity enter via the `30%` borrower adjustment plus Green Switches. | Explicitly label outputs as sovereign context + borrower proof blend; onboard gated Zindi Africa and corporate ESG microdata for `verigreen-ml-v3.0`. |
| **2** | **Axis 1 Equity & Low-Income Recall Deficit** | Even after Isotonic calibration, Q1 low-GDP recall is `0.487`, `<50%` grid recall is `0.357`, and high-gender-gap Brier is `0.1933`. | Keep `access_prob` strictly advisory (never a Z3 hard-reject covenant) and add GSMA/Findex mobile-money features in the next data refresh. |
| **3** | **Axis 2 Discrete Grid-Shock Tail Ratio** | `RMSE/MAE = 1.73` (`> 1.5`) reflects sudden single-year drought or hydro/geothermal plant commissioning spikes. | Refresh Ember annual feeds on schedule (`scripts/fetch_open_data.py`) so `country_causal_history` stays current within 1 year. |
| **4** | **Cold-Start Territory Uncertainty** | Territories completely absent from Ember (`cold_start_macro_xgb`) carry `MAE = 18.92` (`R^2 = +0.0446`). | `scorer.py` emits `"axis2_scoring_path": "cold_start_macro_xgb"` so bank risk officers flag unobserved territories for manual utility verification. |
| **5** | **Temporal Concept Drift Across Triennial Findex Waves** | Global `>= 50%` account rate climbed from `52%` (2014) to `79%` (2024). | Retrain and re-verify `ECE <= 0.05` after each Global Findex release; alert if rolling OOT `ECE > 0.06`. |

---

## 6. Final Go / No-Go Decision Matrix (`verigreen-ml-v2.0`)

| Shipped Artifact | v1.0 Verdict | **v2.0 Verdict** | Pre-Registered Criteria Evidence |
| :--- | :--- | :--- | :--- |
| **`inclusion_model.joblib` (Axis 1 Calibrated LightGBM)** | NO-GO | **CONDITIONAL GO (Advisory Score Only)** | Passes calibration (`ECE 0.0459 <= 0.05`, `MCE 0.1159`), significantly beats v1.0 (`dBrier -0.0214`, `p = 0.001`) and 1D GDP rule (`p = 0.033`), lifts every equity slice, and keeps TreeSHAP error at `9.77e-15`. Must remain advisory (not a Z3 reject gate) due to Q1/Africa/gender-gap recall limits. |
| **`efficiency_model.joblib` (Axis 2 Anchored Causal Residual + Cold-Start XGBoost)** | HARD NO-GO | **GO (Tracked Sovereigns) / CONDITIONAL (Cold-Start)** | Beats Persistence on Group CV RMSE (`3.38` vs `3.52`, `p < 0.0005`, `R^2 0.9799`), beats 1-step temporal holdout on BOTH MAE (`1.68` vs `1.75`, `p = 0.016`) and RMSE (`2.94` vs `3.10`, `p < 0.0005`), beats Frozen-2022 Persistence (`2.70` vs `2.93`), cuts fossil/clean bias by `98%`, achieves `0.85`-pt causal reconciliation across 212 tracked sovereigns (with `ESH` 16y-stale gated to cold-start), keeps TreeSHAP error at `1.09e-6`, and flips cold-start unseen-country `R^2` positive (`+0.0446`, `p = 0.005` vs Mean floor). |
