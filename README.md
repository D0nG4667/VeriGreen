# VeriGreen

**Verified Resource Efficiency. Unlocked Inclusive Capital.**  
*10Alytics Global Hackathon 2026 | Track 2: Finance & UN SDG 12 | Authors: Gabriel Okundaye, David Somenu, Nurudeen Akosile*

![VeriGreen Hero Telemetry Banner](apps/web/public/brand/verigreen-hero-banner.jpg)

VeriGreen is a formally verified AI financial inclusion and green-underwriting operating system. A citizen or micro, small, or medium enterprise (MSME) scans a utility bill or queries by voice to receive a financial readiness score, an SDG 12 resource-efficiency rating, and lower-interest working capital, while banks and regulators receive mathematical Z3 covenant proofs and tamper-evident SHA-256 audit trails against greenwashing.

## Architecture Overview

```mermaid
---
config:
  layout: elk
---
flowchart LR
  subgraph EDGE["Edge PWA (apps/web)"]
    UI["Split-Screen Next.js 16 + React 19 UI"]@{ shape: rounded }
    VOICE["Voice Query & Receipt Capture"]@{ shape: rounded }
  end

  subgraph CTRL["Inference & Agentic Control Plane"]
    API["FastAPI Edge + Typed SSE (apps/api)"]@{ shape: procs }
    GRAPH["5-Phase LangGraph StateGraph (packages/verigreen-ai)"]@{ shape: procs }
    GUARDS["3-Tier Security & PII Guards (packages/verigreen-guards)"]@{ shape: hex }
    ML["Off-Context LightGBM + XGBoost + SHAP"]@{ shape: procs }
  end

  subgraph DOMAIN["Pure Domain & Medallion SSOT"]
    SKEPTIC["Deterministic Skeptic Rules (SK_*)"]@{ shape: diam }
    Z3["Z3 Formal Covenant Solver (unsat_core=True)"]@{ shape: diam }
    SSOT["Polars Bronze-Silver-Gold SSOT (apps/pipeline)"]@{ shape: procs }
  end

  subgraph DATA["Ledger & Semantic Layer"]
    PG["PostgreSQL 16 + pgvector REA Hash-Chain Ledger"]@{ shape: cyl }
    ONT["NVIDIA Auto Ontology MCP (verigreen_ontology_ro)"]@{ shape: cyl }
  end

  VOICE --> UI
  UI -- "HTTP / SSE" --> API
  API --> GUARDS
  GUARDS --> GRAPH
  GRAPH --> ML
  GRAPH --> SKEPTIC
  SKEPTIC --> Z3
  Z3 -- "SAT / UNSAT + Terms" --> GRAPH
  GRAPH -- "Append-Only REA + SHA-256" --> PG
  GRAPH -- "MCP Read-Only SQL" --> ONT
  SSOT -- "Gold Marts + Sample Parquets" --> PG
  SSOT -- "executive_metrics.json" --> UI

  classDef forest fill:#071A12,stroke:#0D7A4E,color:#FFFFFF
  classDef emerald fill:#0D7A4E,stroke:#19B875,color:#FFFFFF
  classDef gold fill:#E29E1C,stroke:#071A12,color:#11221B
  classDef surface fill:#F4F9F6,stroke:#D3E3DB,color:#11221B

  class UI,VOICE,API forest
  class GRAPH,GUARDS,ML,SSOT emerald
  class SKEPTIC,Z3 gold
  class PG,ONT surface
```

## Verified Benchmarks & Evaluation Summary

| Verification Gate | Verified Result | Artifact Reference |
| :--- | :--- | :--- |
| **Medallion Quarantine (MECE)** | `156` verified, `75` quarantined (`231` sovereigns, `0.0` error) | `data/gold/executive_metrics.json` |
| **Africa Priority Opportunity** | `18` of `47` verified markets in Underserved Green Alpha (`48.93%` Findex, `391.01` gCO2e/kWh) | `data/gold/executive_metrics.json` |
| **Axis 1 Financial Access (LightGBM)** | StratifiedGroupKFold ROC-AUC `0.8682` -> `0.8757`, Brier `0.1576` -> `0.1468` | `data/processed/ml_evaluation_report.json` |
| **Axis 2 Efficiency (XGBoost)** | GroupKFold RMSE `24.0298` -> `23.9995`, Standard CV R2 `0.5871` -> `0.6543` | `data/processed/ml_evaluation_report.json` |
| **Grader Calibration Sabotage Gate** | `8/8` passing calibration assertions | `tests/eval_grader_calibration.py` |
| **Adversarial Gold Suite (30 Cases)** | `30/30` exact verdicts (`0.0000` false approvals, F1 `1.0000`) | [docs/ACCURACY_REPORT.md](docs/ACCURACY_REPORT.md) |
| **Certified Ontology SQL (12Q)** | Control `25.0%` -> Treatment `100.0%` exact match (`100.0%` unanswerable refusal) | [docs/ACCURACY_REPORT.md](docs/ACCURACY_REPORT.md) |
| **Pure Domain + SSOT Coverage** | `100.00%` statement coverage (`684/684` statements), `mypy --strict` `0` issues | `packages/verigreen-domain/` |

## 2-Minute Zero-Key Judge Replay

Judges can evaluate the complete VeriGreen loop with **zero external LLM API keys**:

1. **Split-Screen Web App (`apps/web/`):** Run `pnpm --dir apps/web dev` (optionally alongside FastAPI `uv run uvicorn verigreen_api.main:app --reload`) and click the four signed replay cards at the top of `/`:
   - `lagos-coldchain-approved` (`NGA`, Approved, `-280 bps` green discount, `Z3 SAT`)
   - `nairobi-solar-approved` (`KEN`, Approved, `-340 bps` green discount, `Z3 SAT`)
   - `forged-diesel-refuted` (`ZAF`, Rejected by Skeptic `SK_REPLAY` + `SK_PHYSICAL`, `Z3 UNSAT`)
   - `overleveraged-brown-unsat` (`EGY`, Blocked by `RULE_MAX_DSR_40_PCT` + `RULE_SDG12_MIN_GREEN_SCORE_55`, `Z3 UNSAT`)
2. **Regulator Simulator & Cryptographic Lineage:** Inspect `/simulator` (Z3 What-If Capital Pool), `/trace` (SHA-256 chain verifier + Rogue Tamper Simulator), and `/ontology` (Ask the Certified Ledger via `verigreen_ontology_ro`).
3. **Standalone Offline Simulator:** Open [dashboard/index.html](dashboard/index.html) directly in any browser with zero server dependencies.

## Repository Structure & Deliverables

- **Executive Deliverables & Architecture Plans (`reports/` & `docs/`):**
  - [docs/PROPOSAL.md](docs/PROPOSAL.md), [docs/IMPACT_ASSESSMENT.md](docs/IMPACT_ASSESSMENT.md), and [docs/PRODUCTION_SECURITY_STORAGE_PLAN.md](docs/PRODUCTION_SECURITY_STORAGE_PLAN.md) (Better Auth JWKS + MinIO/S3 production hardening plan preserving Zero-Key Hackathon Replay)
  - [docs/ACCURACY_REPORT.md](docs/ACCURACY_REPORT.md) & Architectural Decision Records (`docs/adr/ADR-001`..`ADR-009`)
  - `reports/VeriGreen_Executive_Audit_Report.pdf` (8 pages), `reports/VeriGreen_Decision_Brief.pdf` (2 pages), `reports/VeriGreen_Technical_Monograph.pdf` (8 pages)
  - `reports/VeriGreen_Pitch_Deck.pptx` (12 slides w/ embedded Matplotlib PNGs) & `reports/VeriGreen_Pitch_Deck.pdf` (12 pages)
  - `reports/VeriGreen_Financial_Impact_Model.xlsx` (6 dynamic tabs: `SUM`/`SUMPRODUCT`/`IFERROR`), `reports/charts/01..13*.svg`, `reports/charts/png/*.png`, and `reports/pdf_layout_audit.json`
  - Notebooks: strict executed CRISP-DM sequence `notebooks/01` through `06` rebuilt via `uv run python scripts/build_notebooks.py`
- **Core Packages & Apps:**
  - `packages/verigreen-domain/`: Pure hexagonal domain (`z3_gate.py`, `skeptic/rules.py`, `hash_chain.py`, `simulator.py`, `schemas.py`, `theme.py`)
  - `apps/pipeline/`: Polars Medallion SSOT (`data/`), Dual-Axis LightGBM/XGBoost + SHAP (`ml/`), unified `ReportContext` compilers (`reporting/`)
  - `apps/api/` & `apps/web/`: FastAPI + SSE edge paired with Next.js 16 + React 19 + Tailwind CSS v4 split-screen workbench
  - `packages/verigreen-{ai,guards,db,observability,evals}/`: LangGraph 5-phase workflow, versioned YAML prompts, 3-tier guards, PostgreSQL + `pgvector`, OpenTelemetry FinOps, and calibration eval suites

## Quickstart (Local Workspace)

```powershell
# 1. Sync unified uv Python workspace
uv sync

# 2. Fetch live open SDG 12 & macro datasets, build Gold marts, train ML, and compile deliverables
uv run python scripts/fetch_open_data.py
uv run python scripts/build_crisp_dm_panel.py
uv run python scripts/train_models.py
uv run python scripts/build_deliverables.py --no-browser
uv run python scripts/build_notebooks.py

# 3. Run calibration first, then eval suites, tests, and audits
uv run pytest tests/eval_grader_calibration.py -v
uv run python tests/eval_langsmith_suite.py
uv run python tests/eval_ontology_sql.py
uv run pytest -v --cov=verigreen_domain --cov=verigreen_pipeline.data --cov-fail-under=100
uv run python scripts/check_staged_secrets.py --all
uv run python scripts/audit_deliverables.py
pnpm run md:lint

# 4. Run Next.js 16 frontend checks and dev server
pnpm --dir apps/web install
pnpm --dir apps/web exec biome check .
pnpm --dir apps/web exec tsc --noEmit
pnpm --dir apps/web build

# 5. Optional two-pass <10 MB demo compression helper
bash scripts/compress_demo.sh demo_raw.mp4 reports/VeriGreen_Demo_Under10MB.mp4
```

## Docker Compose v2

```bash
cp .env.example .env
docker compose up -d
# Optional NVIDIA Auto Ontology profile:
docker compose --profile ontology up -d
```

## Live Cloud Deployment (Vercel + FastAPI Cloud + Neon Postgres)

1. **Provision and Seed Neon PostgreSQL 16 + `pgvector` + Managed Auth:**

   ```powershell
   neon login
   neon init -y --org-id <org-id> --project-id <project-id> --branch production --services postgres,auth
   neon deploy
   # Initialize schema.sql, Neon-safe verigreen_ontology_ro role, and seed analytical tables (prefers DATABASE_URL_UNPOOLED):
   uv run python -m verigreen_db.seed_ontology
   # Rotate the read-only ontology role password before exposing production endpoints:
   # ALTER ROLE verigreen_ontology_ro WITH PASSWORD '<strong-password>';
   ```

2. **Deploy FastAPI Inference Edge (`apps/api/` on FastAPI Cloud or Docker):**
   - Set **Application Directory** to `apps/api` (or use `apps/api/Dockerfile` from repo root, which bundles the `.joblib` models and `country_latest_quadrant.json` at `REPO_ROOT=/app`; if deploying `apps/api` standalone without Docker, copy/mount `data/processed/{inclusion_model,efficiency_model}.joblib`, `data/processed/country_latest_quadrant.json`, and `docs/ontology/` and set `REPO_ROOT`). `apps/api/pyproject.toml` declares `fastapi[standard]` and `[tool.fastapi] entrypoint = "verigreen_api.main:app"`.
   - For CI-gated GitHub Actions deploys via [deploy.yml](.github/workflows/deploy.yml), log in and push repository secrets with `uv run --package verigreen-api fastapi login` followed by `uv run --package verigreen-api fastapi cloud setup-ci --secrets-only apps/api`.
   - Set runtime environment variables: `DATABASE_URL` (pooled Neon URL with `?sslmode=require`), `USE_POSTGRES=true`, `REPO_ROOT=/app` (in Docker builds), `AUTO_ONTOLOGY_ENABLED=false` (uses the certified SQL fallback safely without an external MCP sidecar), `CORS_ORIGINS` (accepts either a JSON array like `["https://your-web-app.vercel.app","http://localhost:3000"]` or comma-separated origins `https://your-web-app.vercel.app,http://localhost:3000`, with no trailing slash on origins), optional `CORS_ORIGIN_REGEX=^https://.*verigreen.*\.vercel\.app$` for Vercel preview deployments, plus optional `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, and `LANGSMITH_API_KEY`.
   - Ensure the two trained models (`data/processed/inclusion_model.joblib`, `data/processed/efficiency_model.joblib`) and `data/processed/country_latest_quadrant.json` are present so `/api/v1/underwrite` executes in `joblib_live` + `tree_shap` mode.

3. **Deploy Next.js 16 Edge PWA (`apps/web/` on Vercel, Node.js 26 Active LTS):**
   - Set **Root Directory** to `apps/web` (Node.js `26.x`).
   - Configure `NEXT_PUBLIC_API_URL=https://your-fastapi-cloud-url`, `DATABASE_URL` (pooled Neon string for Next.js API health/session routes), `NEON_AUTH_BASE_URL`, and `NEON_AUTH_COOKIE_SECRET` (32+ bytes from `openssl rand -base64 32`).
   - Run `neon neon-auth domain add https://your-web-app.vercel.app` so Managed Better Auth redirects trust your production origin while keeping Zero-Key Judge Replay routes (`/`, `/simulator`, `/trace`, `/ontology`, `/use-cases`) publicly accessible.
