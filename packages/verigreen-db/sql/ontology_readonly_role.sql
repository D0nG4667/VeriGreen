-- Least-Privilege Read-Only Role for NVIDIA Auto Ontology (ADR-008)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'verigreen_ontology_ro') THEN
        CREATE ROLE verigreen_ontology_ro LOGIN PASSWORD 'change-me-in-env';
    END IF;
END $$;

GRANT CONNECT ON DATABASE verigreen TO verigreen_ontology_ro;
GRANT USAGE ON SCHEMA public TO verigreen_ontology_ro;
GRANT SELECT ON TABLE
    public.macro_green_finance_panel,
    public.country_latest_quadrant,
    public.corporate_sdg12_credit,
    public.agents,
    public.resources,
    public.rea_events
TO verigreen_ontology_ro;

REVOKE CREATE ON SCHEMA public FROM verigreen_ontology_ro;
ALTER ROLE verigreen_ontology_ro SET default_transaction_read_only = on;
ALTER ROLE verigreen_ontology_ro SET statement_timeout = '15s';
