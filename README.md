# VeriGreen

**Verified Resource Efficiency. Unlocked Inclusive Capital.**  
*10Alytics Global Hackathon 2026 | Track 2: Finance & UN SDG 12 | Author: Gabriel Okundaye*

![VeriGreen Hero Telemetry Banner](apps/web/public/brand/verigreen-hero-banner.jpg)

VeriGreen is a formally verified AI financial inclusion and green-underwriting operating system. A citizen or micro, small, or medium enterprise (MSME) snaps a utility bill or supplier invoice to receive a financial readiness score, an SDG 12 resource-efficiency rating, and lower-interest working capital, while banks and regulators receive mathematical covenant proofs and tamper-evident cryptographic audit trails against greenwashing.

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

- **Pure Hexagonal Domain (`packages/verigreen-domain/`):** Zero framework imports, `mypy --strict`, and 100% statement coverage covering Z3 SMT lending covenants (`z3_gate.py`), deterministic invoice/bill forensic rules (`skeptic/rules.py`), SHA-256 hash-chained REA accounting (`hash_chain.py`), typed `*_id` registries (`schemas.py`), and WCAG 2.1 AA palette tokens (`theme.py`).
- **Polars Medallion SSOT (`apps/pipeline/`):** Harmonizes World Bank Global Findex 2025, IMF Financial Access Survey, UNEP SDG 12.2.2 Domestic Material Consumption, and Ember Electricity Carbon Intensity via causal backward `join_asof`, MECE quarantine buckets, and Post-Quarantine Ranking-Flip checks into `data/gold/executive_metrics.json`.
- **Agentic & Guardrail Core (`packages/verigreen-ai/`, `packages/verigreen-guards/`, `packages/verigreen-observability/`):** 5-phase LangGraph underwriting pipeline with isolated `INVESTIGATOR_MODEL` and `SKEPTIC_MODEL`, versioned YAML prompts, non-bypassable 3-tier guards (`input_guard`, `content_filter`, `output_guard`), and LangSmith PII-redacted tracing.
- **Inference Edge & Split-Screen PWA (`apps/api/`, `apps/web/`):** FastAPI + SSE edge paired with a zero-login Next.js 16 + React 19 + Tailwind CSS v4 split-screen workbench and 4 Zero-Key Judge Replay traces.
- **Certified Semantic Layer (`packages/verigreen-db/`, `--profile ontology`):** PostgreSQL 16 + `pgvector` REA ledger and read-only `verigreen_ontology_ro` integration for NVIDIA Auto Ontology.

## Quickstart (Local Workspace)

```powershell
# 1. Sync unified uv Python workspace
uv sync

# 2. Fetch live open SDG 12 & macro inclusion datasets and build Medallion Gold marts
uv run python scripts/fetch_open_data.py
uv run python scripts/build_crisp_dm_panel.py

# 3. Run calibration, domain tests, and hygiene audits
uv run pytest tests/eval_grader_calibration.py -v
uv run pytest packages/verigreen-domain/tests apps/api/tests -v
uv run python scripts/audit_deliverables.py
pnpm run md:lint

# 4. Run Next.js 16 frontend checks and dev server
pnpm --dir apps/web install
pnpm --dir apps/web biome check .
pnpm --dir apps/web dev
```

## Docker Compose v2

```bash
cp .env.example .env
docker compose up -d
# Optional NVIDIA Auto Ontology profile:
docker compose --profile ontology up -d
```
