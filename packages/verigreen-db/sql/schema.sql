-- Canonical VeriGreen PostgreSQL 16 + pgvector Schema (ADR-001, ADR-004, ADR-008)
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Core Resources-Events-Agents (REA) Ledger Tables
CREATE TABLE IF NOT EXISTS agents (
    agent_id UUID PRIMARY KEY,
    agent_type TEXT NOT NULL CHECK (
        agent_type IN ('CITIZEN_MSME', 'LENDER_BANK', 'CORPORATE_BUYER', 'REGULATOR_DFI')
    ),
    country_iso3 CHAR(3) NOT NULL,
    industry_isic TEXT,
    display_label TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS resources (
    resource_id UUID PRIMARY KEY,
    resource_type TEXT NOT NULL CHECK (
        resource_type IN (
            'GREEN_CAPITAL_USD',
            'ENERGY_KWH_SAVED',
            'CO2E_TONNES_AVOIDED',
            'CIRCULAR_MATERIAL_KG'
        )
    ),
    owner_agent_id UUID NOT NULL REFERENCES agents(agent_id),
    quantity NUMERIC(18, 4) NOT NULL CHECK (quantity >= 0),
    proof_phash TEXT,
    proof_embedding VECTOR(768),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rea_events (
    event_id BIGSERIAL PRIMARY KEY,
    application_id UUID NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'INGESTED',
            'ML_SCORED',
            'ONTOLOGY_QUERIED',
            'SKEPTIC_VERIFIED',
            'SKEPTIC_REFUTED',
            'Z3_PROVED',
            'DISBURSED'
        )
    ),
    agent_id UUID NOT NULL REFERENCES agents(agent_id),
    resource_id UUID REFERENCES resources(resource_id),
    execution_id TEXT NOT NULL,
    langsmith_run_id TEXT,
    evidence_call_ids TEXT[] NOT NULL,
    payload JSONB NOT NULL,
    prev_hash CHAR(64) NOT NULL,
    record_hash CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resources_phash
    ON resources (proof_phash)
    WHERE proof_phash IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_rea_events_app
    ON rea_events (application_id, event_id);

-- 2. Medallion CRISP-DM Analytical Tables (for SQL & Auto Ontology Governance)
CREATE TABLE IF NOT EXISTS macro_green_finance_panel (
    iso3 CHAR(3) NOT NULL,
    year INTEGER NOT NULL,
    country_name TEXT NOT NULL,
    region TEXT,
    is_africa BOOLEAN NOT NULL DEFAULT FALSE,
    findex_account_pct DOUBLE PRECISION,
    ext_ember_gco2_per_kwh DOUBLE PRECISION,
    ext_unep_dmc_per_gdp DOUBLE PRECISION,
    ext_unep_dmc_per_capita DOUBLE PRECISION,
    axis1_financial_access_score DOUBLE PRECISION,
    axis2_resource_efficiency_score DOUBLE PRECISION,
    verigreen_quadrant TEXT NOT NULL,
    PRIMARY KEY (iso3, year)
);

CREATE TABLE IF NOT EXISTS country_latest_quadrant (
    iso3 CHAR(3) PRIMARY KEY,
    latest_year INTEGER NOT NULL,
    country_name TEXT NOT NULL,
    region TEXT,
    is_africa BOOLEAN NOT NULL DEFAULT FALSE,
    findex_account_pct DOUBLE PRECISION,
    ext_ember_gco2_per_kwh DOUBLE PRECISION,
    ext_unep_dmc_per_gdp DOUBLE PRECISION,
    ext_unep_dmc_per_capita DOUBLE PRECISION,
    axis1_financial_access_score DOUBLE PRECISION NOT NULL,
    axis2_resource_efficiency_score DOUBLE PRECISION NOT NULL,
    has_complete_dual_axis_evidence BOOLEAN NOT NULL DEFAULT TRUE,
    verigreen_quadrant TEXT NOT NULL,
    quadrant_id TEXT NOT NULL,
    mece_bucket_id TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS corporate_sdg12_credit (
    company_id TEXT PRIMARY KEY,
    iso3 CHAR(3) NOT NULL,
    sector TEXT NOT NULL,
    altman_z DOUBLE PRECISION,
    piotroski_f INTEGER,
    sdg12_aligned BOOLEAN NOT NULL DEFAULT FALSE,
    green_efficiency_score DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS citizen_inclusion_micro (
    respondent_id TEXT PRIMARY KEY,
    iso3 CHAR(3) NOT NULL,
    location_type TEXT,
    cellphone_access BOOLEAN,
    bank_account INTEGER CHECK (bank_account IN (0, 1))
);
