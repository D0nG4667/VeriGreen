# VeriGreen - Product Requirements Document (PRD)

**Document Version:** 1.0 (Hackathon Lock - 10Alytics Global Hackathon 2026)  
**Authors:** Gabriel Okundaye, David Somenu, Nurudeen Akosile  
**Track:** Track 2 - Finance (UN SDG 12: Responsible Consumption & Production)  
**Target Stakeholders:** Citizens & Informal MSMEs (Africa & Global), Commercial Banks & Corporations, Central Banks / Ministries / DFIs  
**Implementation Target:** Autonomous Antigravity Engineering Agent & Multidisciplinary Squad  

---

## 1. Executive Summary & Mission

### 1.1 Vision

Create a globally scalable, mathematically verifiable financial inclusion and green-underwriting operating system that turns verified resource efficiency into affordable working capital for everyday citizens and small businesses, while giving banks, corporations, and governments cryptographic proof against greenwashing.

### 1.2 The Core Problem (Track 2 & SDG 12)

Across Africa and emerging markets globally, access to formal finance and environmental sustainability fail in tandem:

- **The Financial Exclusion Gap:** According to the World Bank Global Findex 2025, while global account ownership reached 79%, formal saving sits at just 40% in low- and middle-income countries (LMICs), and 1 in 4 LMIC adults experienced an income shock from a natural disaster. The IFC MSME Finance Gap (2026 benchmarks) documents a **$4 trillion** MSME credit gap across emerging markets (**$1.1 trillion** in LMICs).
- **The Resource-Blind Lending Trap:** Financial institutions allocate trillions in capital without measuring operational energy waste, material intensity (UN SDG 12.2.2), or carbon footprint per dollar financed. Thin-file but highly resource-efficient small businesses are rejected for lacking traditional collateral, while resource-wasteful incumbents continue receiving cheap capital.
- **The Greenwashing & Trust Deficit:** Voluntary sustainability-linked lending collapses under fabricated electricity bills, recycled receipt photos, inconsistent ESG definitions, and LLM hallucinations during automated underwriting.

### 1.3 The VeriGreen Solution

**VeriGreen** bridges inclusive finance and SDG 12 through a **Quad-Stakeholder Flywheel** built on six core architectural pillars:

1. **Dual-Axis Classical ML + SHAP (Off-Context Inference):** Off-context `LightGBM` (Axis 1: Financial Access & Qualification Probability, $P_{\text{access}}$) and `XGBoost` (Axis 2: Resource Efficiency & SDG 12 Potential, $S_{\text{green}}$) surface **"Underserved Green Alpha"**: creditworthy, resource-efficient borrowers currently locked out of formal finance.
2. **Five-Phase LangGraph Pipeline with Adversarial Skeptic:** Structured multimodal extraction (`LangChain`) paired with an independent Skeptic node (`SKEPTIC_MODEL` isolated from `INVESTIGATOR_MODEL`) that runs deterministic forensic rules (`SK_ARITH`, `SK_TARIFF`, `SK_REPLAY`, `SK_PHYSICAL`, `SK_TEMPORAL`, `SK_CLAIM_VS_ESG`) and `pgvector` duplicate detection before trusting vision outputs.
3. **Formal SMT Policy Gate:** A `z3-solver` theorem prover (`packages/verigreen-domain/src/verigreen_domain/policy/z3_gate.py`) mathematically verifies debt-service caps and SDG 12 resource covenants identically at loan origination and post-hoc audit (`SAT` with rate discount or `UNSAT` with exact violated covenant core).
4. **Canonical REA Ledger + SHA-256 Hash Chain:** Every resource flow (`GREEN_CAPITAL_USD`, `ENERGY_KWH_SAVED`, `CO2E_TONNES_AVOIDED`, `CIRCULAR_MATERIAL_KG`) writes to an append-only, tamper-evident PostgreSQL ledger (`packages/verigreen-db/`) with a live `/verify-chain` tamper detector.
5. **Certified Semantic Reasoning Layer (`NVIDIA Auto Ontology`):** Human-certified `SqlAttribute` KPIs exposed via `auto-ontology-mcp` and `langchain-mcp-adapters`, eliminating metric drift and hallucinated SQL during executive and agent Q&A.
6. **Continuous Observability & Gold Dataset Evals (`LangSmith`):** Full trace telemetry across every agent phase plus calibrated Gold Dataset benchmarks (`tests/eval_grader_calibration.py` + `tests/eval_langsmith_suite.py`) quantifying accuracy, calibration, and honest failure boundaries (`docs/ACCURACY_REPORT.md`).

---

## 2. Target Personas & User Journeys

| Persona | Primary Pain Point | Core VeriGreen Workflow | Measurable Value Delivered |
| :--- | :--- | :--- | :--- |
| **1. Citizen / Informal MSME Owner** (e.g., Lagos agro-processor, Nairobi solar kiosk, regional artisan) | Locked out of bank credit despite steady cashflows and energy-saving habits; cannot navigate complex loan forms. | Opens zero-login Mobile PWA -> Snaps utility bill, supplier invoice, or mobile-money statement (or taps Voice Query button) -> Receives 1-line glanceable score & green loan offer -> Approves human-gated consent -> Shares SDG 12 Impact Card. | Faster financial readiness assessment, up to 450 bps lower APR for verified efficiency, zero-jargon action guidance. |
| **2. Commercial Bank / Fintech / Corporate Buyer** | High underwriting cost for thin-file SMEs; severe greenwashing exposure in Scope 3 supplier finance and ESG loan books. | Inspects 4-Quadrant Capital Matrix -> Reviews SHAP barriers & Skeptic proof trace -> Verifies Z3 `SAT` certificate -> Queries certified green portfolio via Natural Language SQL Drawer -> Approves or integrates via Underwriting API. | Unlocks profitable *Underserved Green Alpha* cohorts while blocking forged proofs before disbursement. |
| **3. Government / Central Bank / DFI Regulator** (AfDB, World Bank, Green Funds) | Cannot measure whether concessional SME credit and subsidies actually lower national material/carbon intensity. | Filters Global/Africa Choropleth Map -> Runs **What-If Subsidy & Policy Simulator** -> Audits hash-chained disbursement ledger via `/verify-chain` -> Queries SDG 12.2.2 progress via NVIDIA Auto Ontology. | Verifiable tonnes of CO2e and material waste avoided per $1,000 of concessional capital deployed. |
| **4. Hackathon Judge & Public Voter** | Limited evaluation window (2 to 5 minutes); no time to configure API keys or sign up for accounts. | Clicks **Zero-Key Instant Replay** -> Steps through 4 verified traces (2 Approved, 1 Skeptic-Refuted Spoof, 1 Z3 Covenant Block) -> Clicks **Simulate Tamper** -> Views `ACCURACY_REPORT.md` & LangSmith eval scorecards. | Instant hands-on proof of technical depth, anti-hallucination rigor, and real empirical impact. |

---

## 3. Functional Requirements

### FR-01: Zero-Login Split-Screen Dual Surface (`apps/web/` - Next.js 16)

- **Left Surface (35% desktop / full mobile: Citizen & MSME Edge):**
  - Proof-first document upload (electricity bill, diesel/fuel receipt, supplier invoice, or pre-loaded sample bills) plus one-tap Voice Query button (Web Speech API with audio upload fallback).
  - Returns a single glanceable status banner, e.g., *"Verified Clean-Energy Shift | Green Score 78/100 | Eligible for $1,200 Working Capital (-230 bps APR)"*.
  - Explicit human-in-the-loop consent button (**"Confirm & Sign Green Credit Offer"**) wired to LangGraph `interrupt()` before any `DISBURSED` REA event commits.
  - Generates a downloadable/shareable **Personal SDG 12 Impact Card** (designed for public voting virality).
- **Right Surface (65% desktop: Enterprise & Government Command Center):**
  - Synchronized via **Server-Sent Events (SSE)** so actions on the left edge update the right command map, KPI counters, and audit ledger in under 500ms.
  - Houses four navigation views: **4-Quadrant Capital Map**, **Live Underwriting & Trace Lineage**, **What-If Policy Simulator**, and **Ask the Certified Ledger (Auto Ontology)**.

### FR-02: Five-Phase LangGraph Underwriting Pipeline

```mermaid
---
config:
  layout: elk
---
flowchart LR
  START_NODE(["START"]) --> PLAN["1. plan_node (ISO-3 + Sector + Artifact Plan)"]@{ shape: rounded }
  PLAN --> EXEC["2. execute_node (INVESTIGATOR_MODEL OCR + Off-Context ML/SHAP)"]@{ shape: procs }
  EXEC --> ANALYZE["3. analyze_node (Auto Ontology MCP Baselines + YAML Memo)"]@{ shape: procs }
  ANALYZE --> SKEPTIC["4. skeptic_challenge_node (SKEPTIC_MODEL + SK_* + pgvector)"]@{ shape: diam }
  SKEPTIC --> GATE["5. coverage_gap_and_z3_finalize_gate_node"]@{ shape: diam }

  GATE -- "Missing required artifacts" --> MISS(["MISSING_EVIDENCE"])
  GATE -- "Skeptic REFUTED or Z3 UNSAT" --> REJECT(["REJECTED + Minimal UNSAT Core"])
  GATE -- "SURVIVED + Z3 SAT + >=3 Citations" --> HITL{"Human Consent interrupt()"}
  HITL -- "Approved & Signed" --> COMMIT["commit_disbursement_node (SHA-256 REA Event)"]@{ shape: cyl }
  HITL -- "Declined" --> REJECT
  COMMIT --> END_NODE(["END"])

  classDef emerald fill:#0D7A4E,stroke:#19B875,color:#FFFFFF
  classDef gold fill:#E29E1C,stroke:#071A12,color:#11221B
  classDef danger fill:#C83E37,stroke:#071A12,color:#FFFFFF
  classDef forest fill:#071A12,stroke:#0D7A4E,color:#FFFFFF

  class PLAN,EXEC,ANALYZE,COMMIT emerald
  class SKEPTIC,GATE,HITL gold
  class MISS,REJECT danger
  class START_NODE,END_NODE forest
```

Every application executes through a deterministic `langgraph` `StateGraph` (`packages/verigreen-ai/`) backed by `PostgresSaver` checkpointing:

1. **`plan_node`:** Classifies applicant country (`iso3`), sector (`ISIC`), and required evidence checks; emits initial `INGESTED` REA event.
2. **`execute_node`:** Runs structured multimodal extraction (`INVESTIGATOR_MODEL` + Pydantic v2 schema) on uploaded proofs AND invokes off-context Python ML scoring (`Axis 1 LightGBM` + `Axis 2 XGBoost` + `SHAP`), returning compact JSON plus `execution_id`.
3. **`analyze_node`:** Queries historical country/sector baselines via `auto-ontology-mcp` (`langchain-mcp-adapters`), synthesizes SHAP inclusion barriers and resource-efficiency strengths, and drafts a cited underwriting memo using versioned YAML prompts.
4. **`skeptic_challenge_node`:** Independent adversarial verification node (`SKEPTIC_MODEL`) executing deterministic forensic checks (`SK_ARITH`, `SK_TARIFF`, `SK_REPLAY`, `SK_PHYSICAL`, `SK_TEMPORAL`, `SK_CLAIM_VS_ESG`), `pgvector` perceptual-hash similarity (>0.92 across 72h), OCR prompt-injection defense (`verigreen_guards.input_guard`), and Ember/UNEP baseline cross-checks. Emits `SKEPTIC_VERIFIED` (`SURVIVED`) or `SKEPTIC_REFUTED` (`REFUTED`).
5. **`coverage_gap_and_z3_finalize_gate_node`:**
   - Runs deterministic `MISSING_EVIDENCE` artifact check (`verigreen_guards.content_filter`) before Z3.
   - Invokes deterministic `z3-solver` (`packages/verigreen-domain/src/verigreen_domain/policy/z3_gate.py`) over verified figures.
   - Hard server-side invariant: **architecturally rejects** any `APPROVED` outcome unless `skeptic_verdict == "SURVIVED"`, `z3_status == "SAT"`, `missing_artifacts` is empty, and `len(evidence_call_ids) >= 3`.
   - Pauses at LangGraph `interrupt()` for human approval before writing the final `DISBURSED` REA event.

### FR-03: Formal Z3 SMT Policy & Green Covenant Engine

- Executes identically at origination and post-hoc compliance audit.
- Default named assertions tracked via `solver.assert_and_track(...)`:
  - `RULE_SKEPTIC_PROOF_SURVIVED`: `skeptic_ok == True`
  - `RULE_MAX_DSR_40_PCT`: `existing_monthly_debt + (requested_loan / term_months) <= monthly_verified_revenue * 0.40`
  - `RULE_SDG12_MIN_GREEN_SCORE_55`: `green_efficiency_score >= 55.0`
  - `RULE_MAX_ENERGY_INTENSITY_25_PCT`: `energy_intensity_ratio <= 0.25`
  - `RULE_MAX_LOAN_3X_MONTHLY_REV`: `requested_loan <= monthly_verified_revenue * 3.0`
  - `RULE_MIN_BANK_SPREAD_FLOOR`: `approved_rate_bps >= bank_cost_of_funds_bps + min_spread_bps`
- Deterministic Green APR Discount: `min(450, int((green_efficiency_score - 55.0) * 10))` basis points bounded by bank spread floor when `SAT`.
- Returns exact minimal `unsat_core()` covenant names when `UNSAT` so borrowers receive actionable remediation steps.

### FR-04: Off-Context Dual-Axis Classical ML & SHAP Engine

- Runs outside LLM context windows; models trained offline in CRISP-DM Notebooks `04` and `05`, serialized via `joblib` with version hashes.
- **Axis 1 (`inclusion_model.joblib` - LightGBM Classifier):** Predicts formal financial access probability ($P_{\text{access}} \in [0, 1]$) trained on African & global microdata (`africa_inclusion_micro.csv` + causal country macro context), outputting top 5 SHAP feature attributions.
- **Axis 2 (`efficiency_model.joblib` - XGBoost Model):** Predicts Resource-Efficiency & SDG 12 Potential ($S_{\text{green}} \in [0, 100]$) trained on corporate ESG/SDG 12 & financial health data (`corporate_esg_sdg12.csv`) fused with UNEP SDG 12.2.2 and Ember grid carbon intensity.
- **Capital Allocation Quadrants:** Classifies every country and MSME into four MECE verified buckets (after quarantining incomplete/outlier records):
  1. **Underserved Green Alpha** (`underserved_green_alpha`: Low Access, High Efficiency)
  2. **Green Leaders** (`green_leaders`: High Access, High Efficiency)
  3. **Brown Incumbents** (`brown_incumbents`: High Access, Low Efficiency)
  4. **Structural Priority** (`structural_priority`: Low Access, Low Efficiency)

### FR-05: Canonical REA Accounting Ledger & SHA-256 Tamper Verifier

- Three core PostgreSQL 16 + `pgvector` tables: `agents`, `resources`, `rea_events`.
- Every event stores `execution_id`, `evidence_call_ids[]`, `langsmith_run_id`, `prev_hash`, and `record_hash = SHA-256(prev_hash || canonical_json(payload) || execution_id || utc_timestamp)`.
- Exposes `POST /api/v1/audit/verify-chain` and an interactive **"Simulate Rogue DB Tamper"** demo control (in a sandboxed verification copy) that mutates one historical field and proves instant cryptographic break detection at the exact `event_id`.

### FR-06: Certified Semantic Query Layer (NVIDIA Auto Ontology)

- Connects to PostgreSQL via a strict read-only role (`verigreen_ontology_ro`, `default_transaction_read_only = on`, `statement_timeout = 15s`).
- Certifies 6 domain `SqlAttribute` KPIs across VeriGreen's 6 tables and exports portable **Apache Ossie YAML** (`docs/ontology/verigreen_ossie.yaml`).
- Exposed both to **LangGraph agents** via `auto-ontology-mcp` (`langchain-mcp-adapters`) and to **executives** via the Next.js **"Ask the Certified Ledger"** drawer (`POST /api/v1/ontology/ask` SSE), displaying natural-language answers alongside the exact executed SQL and row-set SHA-256 hash.

### FR-07: What-If Policy, Rate Subsidy & SDG 12 Impact Simulator

- Interactive sliders for banks and central banks: Target Region/Country (`Africa`, `Global`, or specific `iso3`), Concessional Credit Pool ($M USD), Green Rate Subsidy (0 to 450 bps), and Minimum SDG 12 Efficiency Threshold (50 to 85).
- Deterministic formula engine computing projected MSMEs banked, capital shifted into *Underserved Green Alpha*, MWh/diesel displaced, tonnes of $\text{CO}_2\text{e}$ avoided (anchored in country Ember $g\text{CO}_2/\text{kWh}$), and material intensity reduction (anchored in UNEP SDG 12.2.2).

### FR-08: Zero-Key Judge Replay Mode

- Accessible directly from the landing page header with zero authentication and zero API keys required.
- Pre-bundles **4 end-to-end deterministic replay traces** stored as signed JSON artifacts:
  1. *Lagos Cold-Chain Agro-Processor* - **APPROVED (`SAT`, +280 bps Green Discount)**
  2. *Nairobi Solar Micro-Kiosk* - **APPROVED (`SAT`, +340 bps Green Discount)**
  3. *Forged Diesel-Bill Greenwashing Claim* - **REJECTED BY SKEPTIC (Duplicate `pgvector` hash + physical kWh contradiction)**
  4. *Over-Leveraged Brown Manufacturing Plant* - **BLOCKED BY Z3 COVENANT (`UNSAT`: `RULE_MAX_DSR_40_PCT`, `RULE_SDG12_MIN_GREEN_SCORE_55`)**
- Clicking any trace animates the 5-phase timeline, renders SHAP waterfalls, displays Z3 proof cores, and opens the clickable tool-call Lineage Drawer.

---

## 4. CRISP-DM Medallion Warehouse & External Enrichment Specification

| Layer | Table Name | Grain | Core Track 2 Sources | External CRISP-DM Enrichment Sources |
| :--- | :--- | :--- | :--- | :--- |
| **Macro Sovereign** | `macro_green_finance_panel` & `country_latest_quadrant` | `iso3 x year` (2014 to 2025, ~210 economies) | World Bank Global Findex 2025 (WDI + Data360), IMF Financial Access Survey (FAS), IMF Green Bonds & Climate Dashboard | **UNEP Global Material Flows (SDG 12.2.2):** Domestic Material Consumption per GDP & per capita; **Ember Yearly Electricity Data:** Grid Carbon Intensity ($g\text{CO}_2\text{e}/\text{kWh}$); **World Bank WDI:** Electricity access, clean cooking, renewable share |
| **Corporate / SME** | `corporate_sdg12_credit` | `company_id` (50,000+ firms) | Kaggle Global Corporate ESG & Financial Dataset (Altman Z-score, Piotroski F-score, SDG 12 alignment flag) + ESG Risk Monitoring calibration table | Sector-level carbon & material intensity priors joined via industry/country `iso3` |
| **Citizen Micro** | `citizen_inclusion_micro` | `respondent_id` (~23k to 33k+ adults) | Zindi/Kaggle Financial Inclusion in Africa microdata (`bank_account` target + demographics/mobile access) | Country infrastructure & climate-vulnerability context joined via `iso3` |

**Mandatory CRISP-DM Artifacts (`notebooks/`):**

1. `01_business_understanding.ipynb` - Objective functions, SDG 12 KPIs, REA conservation equations.
2. `02_data_understanding_eda.ipynb` - Missingness, wave alignment, regional & Africa vs. Global distributions.
3. `03_data_preparation_external_enrichment.ipynb` - Deterministic causal `join_asof` (`iso3 x year`), winsorization, MECE quarantine & ranking-flip check, quadrant derivation, `DATA_MANIFEST.json` SHA-256 verification.
4. `04_modeling_dual_axis_shap.ipynb` - `LightGBM` (Axis 1) + `XGBoost` (Axis 2) training, hyperparameter tuning, held-out `SHAP` global/local explanations.
5. `05_evaluation_ablation_calibration.ipynb` - **Core Finance Only vs. Core + External SDG 12 Ablation Study**, ROC-AUC, PR-AUC, F1, RMSE, Brier Calibration curves, and error analysis.
6. `06_deployment_impact_simulation.ipynb` - Artifact export (`.joblib`, `.parquet`, `.json`) + impact conversion formulas verified against FastAPI endpoints.

---

## 5. Gold Dataset Evaluations & Observability (`LangSmith` + `ACCURACY_REPORT.md`)

VeriGreen enforces **four automated evaluation layers** before release:

### Layer 0: Grader Calibration (`tests/eval_grader_calibration.py`)

- Proves evaluators catch 6 deliberately sabotaged outputs + 1 clean positive control + summary F1/FAR check (`8/8` mandatory pass before gold suite execution).

### Layer 1: LangSmith Adversarial Underwriting & Greenwashing Gold Eval (`tests/eval_langsmith_suite.py`)

- **Dataset (`verigreen-gold-underwriting-v1`):** 30 curated cases (`tests/fixtures/gold_30_cases.json`: 15 valid sustainable MSMEs + 15 adversarial traps covering cloned receipts, screen spoofs, impossible energy-to-revenue ratios, missing artifacts, debt-service violations, low SDG 12 scores, and prompt-injection payloads).
- **Deterministic Evaluators:** `verdict_exact_match`, `zero_false_approval` (100% invariant), `z3_unsat_core_match`, `evidence_citations_non_empty`, `coverage_gap_enforced`, `pii_zero_leak`, and summary `adversarial_f1` / `false_approval_rate`.

### Layer 2: CRISP-DM Dual-Axis ML Ablation & Calibration Eval (`notebooks/05_evaluation_ablation_calibration.ipynb`)

- Compares **Baseline (Core Finance features)** vs. **Enriched (Core + External UNEP/Ember/WDI SDG 12 features)** using 5-fold stratified & group cross-validation.
- Logs ROC-AUC, PR-AUC, F1, RMSE, Brier Score, and calibration curves directly into `docs/ACCURACY_REPORT.md`.

### Layer 3: NVIDIA Auto Ontology Text-to-SQL Gold Eval (`tests/eval_ontology_sql.py`)

- 12 domain questions with verified gold PostgreSQL queries comparing **Control (Raw DDL prompting)** vs. **Treatment (Certified Auto Ontology via MCP)**.
- Scored deterministically by canonicalized PostgreSQL row-set equivalence (no LLM judge).

---

## 6. Non-Functional Requirements

- **Latency Targets:** Classical ML + SHAP inference `< 120 ms` (p95); Z3 SMT solver `< 25 ms` (p95); full 5-phase LangGraph run `< 8 s` with live SSE streaming (`< 300 ms` first event); Zero-Key Replay `< 100 ms`.
- **Resilience & Zero-Failure Demo Mode:** If external LLM or Auto Ontology containers are offline or rate-limited during judging, the frontend retains full functionality across the 4-Quadrant Map, What-If Simulator, Classical ML scoring, Z3 covenant solver, `/verify-chain`, and all 4 Zero-Key Replay traces.
- **Security & Governance:** Zero hardcoded secrets; strict Pydantic v2 environment validation; read-only PostgreSQL role for Auto Ontology; SQL injection prevention via parameterized SQLAlchemy/psycopg queries; CORS locked to configured origins; PII stripped from LangSmith traces via `verigreen_guards.output_guard`. Production bank cutover extends this baseline via Better Auth JWKS tenant RBAC and MinIO/S3 WORM proof object storage ([ADR-009](docs/adr/ADR-009.md), [docs/PRODUCTION_SECURITY_STORAGE_PLAN.md](docs/PRODUCTION_SECURITY_STORAGE_PLAN.md)) while keeping `DEMO_ZERO_KEY_MODE` open for hackathon judging.
- **Accessibility & UX:** WCAG 2.1 AA contrast across dark and light brand surfaces, responsive mobile-first PWA layout for citizen scanning, tabular numerals (`font-variant-numeric: tabular-nums`) on all financial metrics and hashes.

---

## 7. 10Alytics Global Hackathon 2026 - Submission & Rubric Compliance Matrix

| Judging Criterion / Rule | Weight / Constraint | VeriGreen Verification Artifact |
| :--- | :--- | :--- |
| **Problem Relevance & Understanding** | 20% | Quantified Track 2 + SDG 12 gap using Global Findex 2025, IFC $4T gap, UNEP SDG 12.2.2, Ember carbon intensity (`docs/PROPOSAL.md`, Slide 2). |
| **Innovation & Creativity** | 20% | Unified REA Ledger + Z3 Formal Covenant Gate + LangGraph Adversarial Skeptic + SHA-256 Chain + NVIDIA Auto Ontology (`docs/adr/ADR-001` to `008`). |
| **Technical Implementation** | 20% | Working Next.js 16 + FastAPI + LangGraph + LangSmith + Compose v2 app + 6 CRISP-DM notebooks + Gold Eval Suites (`docs/ACCURACY_REPORT.md`). |
| **Impact & Scalability** | 20% | Quad-stakeholder value loop (Citizens, Banks, Gov/DFIs), What-If Policy Simulator, zero-migration enterprise ontology story (`docs/IMPACT_ASSESSMENT.md`). |
| **User Experience & Product Design** | 10% | Brand-cohesive split-screen PWA, 1-line glanceable mobile edge alerts, Zero-Key 2-Min Replay, interactive Lineage Trace Drawer. |
| **Presentation & Pitch** | 10% | Strictly **12-slide compiled PDF** (Team Name & all members on Slide 1) + **<10 MB MP4 demo video** + public GitHub repo with deployment `README.md`. |
