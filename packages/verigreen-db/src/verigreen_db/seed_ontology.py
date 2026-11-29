"""Relational ontology dataset loader, SQLite mirror builder, and PostgreSQL seeder (ADR-008)."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

import psycopg
from sqlalchemy import create_engine, text

from verigreen_db.repositories import StoredREAEvent
from verigreen_db.session import normalize_postgres_url

_DEFAULT_CORPORATE_BENCHMARKS: tuple[tuple[str, str, str, float, int, bool, float], ...] = (
    ("CORP-NGA-01", "NGA", "Agro-Processing & Cold Chain", 3.45, 7, True, 81.2),
    ("CORP-KEN-01", "KEN", "Distributed Solar & Microgrids", 3.82, 8, True, 88.4),
    ("CORP-ZAF-01", "ZAF", "Heavy Metals & Foundry", 2.15, 5, False, 49.0),
    ("CORP-GHA-01", "GHA", "Circular Packaging & Recycling", 3.21, 7, True, 79.5),
    ("CORP-MAR-01", "MAR", "Renewable Textiles", 3.10, 6, True, 74.8),
    ("CORP-EGY-01", "EGY", "Petrochemicals & Cement", 1.95, 4, False, 44.3),
    ("CORP-RWA-01", "RWA", "Clean Logistics & EVs", 3.58, 7, True, 85.6),
    ("CORP-BRA-01", "BRA", "Sustainable Forestry & Pulp", 3.64, 8, True, 83.9),
)


@lru_cache(maxsize=4)
def _read_quadrant_rows_cached(path_str: str, mtime_ns: int) -> tuple[dict[str, Any], ...]:
    del mtime_ns
    raw = json.loads(Path(path_str).read_text(encoding="utf-8"))
    return tuple(raw) if isinstance(raw, list) else ()


def _read_quadrant_rows(repo_root: Path) -> list[dict[str, Any]]:
    q_path = repo_root / "data" / "processed" / "country_latest_quadrant.json"
    if not q_path.is_file():
        return []
    return list(_read_quadrant_rows_cached(str(q_path), q_path.stat().st_mtime_ns))


@lru_cache(maxsize=4)
def _read_macro_panel_parquet_cached(path_str: str, mtime_ns: int) -> tuple[dict[str, Any], ...]:
    del mtime_ns
    try:
        import pyarrow.parquet as pq  # type: ignore[import-untyped]

        table = pq.read_table(Path(path_str))
        raw_rows = table.to_pylist()
        panel_rows: list[dict[str, Any]] = []
        for r in raw_rows:
            iso3 = str(r.get("iso3") or "")[:3].upper()
            year_val = r.get("year")
            if not iso3 or year_val is None:
                continue
            panel_rows.append(
                {
                    "iso3": iso3,
                    "year": int(year_val),
                    "country_name": str(r.get("country_name") or iso3),
                    "region": str(
                        r.get("region") or ("Africa" if r.get("is_africa") else "Global")
                    ),
                    "is_africa": bool(r.get("is_africa")),
                    "findex_account_pct": r.get("findex_account_pct"),
                    "ext_ember_gco2_per_kwh": r.get("ext_ember_gco2_per_kwh"),
                    "ext_unep_dmc_per_gdp": r.get("ext_unep_dmc_per_gdp"),
                    "ext_unep_dmc_per_capita": r.get("ext_unep_dmc_per_capita"),
                    "axis1_financial_access_score": r.get("axis1_financial_access_score"),
                    "axis2_resource_efficiency_score": r.get("axis2_resource_efficiency_score"),
                    "verigreen_quadrant": str(r.get("verigreen_quadrant") or "Structural Priority"),
                }
            )
        return tuple(panel_rows)
    except Exception:
        return ()


def _read_macro_panel_rows(
    repo_root: Path,
    fallback_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Read historical (iso3, year) rows from data/gold/macro_green_finance_panel.parquet when available."""
    parquet_path = repo_root / "data" / "gold" / "macro_green_finance_panel.parquet"
    if parquet_path.is_file():
        cached = _read_macro_panel_parquet_cached(
            str(parquet_path), parquet_path.stat().st_mtime_ns
        )
        if cached:
            return list(cached)
    return fallback_rows


def load_ontology_datasets(
    repo_root: Path,
    rea_events: Sequence[StoredREAEvent] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Load relational rows for all 6 VeriGreen tables declared in schema.sql."""
    quad_rows = _read_quadrant_rows(repo_root)
    latest_rows: list[dict[str, Any]] = []
    fallback_macro_rows: list[dict[str, Any]] = []
    for row in quad_rows:
        iso3 = str(row.get("iso3") or "")[:3].upper()
        if not iso3:
            continue
        latest_year = int(row.get("latest_year") or 2024)
        clean_row = {
            "iso3": iso3,
            "latest_year": latest_year,
            "country_name": str(row.get("country_name") or iso3),
            "region": str(row.get("region") or ("Africa" if row.get("is_africa") else "Global")),
            "is_africa": bool(row.get("is_africa")),
            "findex_account_pct": row.get("findex_account_pct"),
            "ext_ember_gco2_per_kwh": row.get("ext_ember_gco2_per_kwh"),
            "ext_unep_dmc_per_gdp": row.get("ext_unep_dmc_per_gdp"),
            "ext_unep_dmc_per_capita": row.get("ext_unep_dmc_per_capita"),
            "axis1_financial_access_score": float(row.get("axis1_financial_access_score") or 0.0),
            "axis2_resource_efficiency_score": float(
                row.get("axis2_resource_efficiency_score") or 0.0
            ),
            "has_complete_dual_axis_evidence": bool(row.get("has_complete_dual_axis_evidence")),
            "verigreen_quadrant": str(row.get("verigreen_quadrant") or "Structural Priority"),
            "quadrant_id": str(row.get("quadrant_id") or "structural_priority"),
            "mece_bucket_id": str(row.get("mece_bucket_id") or "quarantined_incomplete_or_outlier"),
        }
        latest_rows.append(clean_row)
        fallback_macro_rows.append(
            {
                "iso3": iso3,
                "year": latest_year,
                "country_name": clean_row["country_name"],
                "region": clean_row["region"],
                "is_africa": clean_row["is_africa"],
                "findex_account_pct": clean_row["findex_account_pct"],
                "ext_ember_gco2_per_kwh": clean_row["ext_ember_gco2_per_kwh"],
                "ext_unep_dmc_per_gdp": clean_row["ext_unep_dmc_per_gdp"],
                "ext_unep_dmc_per_capita": clean_row["ext_unep_dmc_per_capita"],
                "axis1_financial_access_score": clean_row["axis1_financial_access_score"],
                "axis2_resource_efficiency_score": clean_row["axis2_resource_efficiency_score"],
                "verigreen_quadrant": clean_row["verigreen_quadrant"],
            }
        )

    macro_rows = _read_macro_panel_rows(repo_root, fallback_macro_rows)
    corp_rows = [
        {
            "company_id": cid,
            "iso3": iso3,
            "sector": sector,
            "altman_z": altman_z,
            "piotroski_f": piotroski_f,
            "sdg12_aligned": sdg12_aligned,
            "green_efficiency_score": green_score,
        }
        for (
            cid,
            iso3,
            sector,
            altman_z,
            piotroski_f,
            sdg12_aligned,
            green_score,
        ) in _DEFAULT_CORPORATE_BENCHMARKS
    ]

    agents_by_id: dict[str, dict[str, Any]] = {}
    resources_by_id: dict[str, dict[str, Any]] = {}
    event_rows: list[dict[str, Any]] = []
    for ev in rea_events or ():
        if ev.agent_id not in agents_by_id:
            iso3 = str(ev.payload.get("country_iso3") or "NGA")[:3].upper()
            agents_by_id[ev.agent_id] = {
                "agent_id": ev.agent_id,
                "agent_type": "CITIZEN_MSME",
                "country_iso3": iso3,
                "industry_isic": str(ev.payload.get("industry_isic") or "UNSPECIFIED"),
                "display_label": f"Agent {ev.agent_id}",
                "created_at": ev.created_at_iso,
            }
        if ev.resource_id and ev.resource_id not in resources_by_id:
            resources_by_id[ev.resource_id] = {
                "resource_id": ev.resource_id,
                "resource_type": "GREEN_CAPITAL_USD",
                "owner_agent_id": ev.agent_id,
                "quantity": float(ev.payload.get("requested_loan_usd") or 0.0),
                "proof_phash": None,
                "metadata": json.dumps(ev.payload, sort_keys=True),
                "created_at": ev.created_at_iso,
            }
        event_rows.append(
            {
                "event_id": ev.event_id,
                "application_id": ev.application_id,
                "event_type": ev.event_type,
                "agent_id": ev.agent_id,
                "resource_id": ev.resource_id,
                "execution_id": ev.execution_id,
                "langsmith_run_id": ev.langsmith_run_id,
                "evidence_call_ids": json.dumps(list(ev.evidence_call_ids)),
                "payload": json.dumps(ev.payload, sort_keys=True),
                "prev_hash": ev.prev_hash,
                "record_hash": ev.record_hash,
                "created_at": ev.created_at_iso,
            }
        )

    return {
        "country_latest_quadrant": latest_rows,
        "macro_green_finance_panel": macro_rows,
        "corporate_sdg12_credit": corp_rows,
        "agents": list(agents_by_id.values()),
        "resources": list(resources_by_id.values()),
        "rea_events": event_rows,
    }


def build_inmemory_sqlite_mirror(
    repo_root: Path,
    rea_events: Sequence[StoredREAEvent] | None = None,
) -> sqlite3.Connection:
    """Create a relational SQLite mirror matching all 6 certified PostgreSQL tables."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE agents (
            agent_id TEXT PRIMARY KEY,
            agent_type TEXT NOT NULL,
            country_iso3 TEXT NOT NULL,
            industry_isic TEXT,
            display_label TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE resources (
            resource_id TEXT PRIMARY KEY,
            resource_type TEXT NOT NULL,
            owner_agent_id TEXT NOT NULL,
            quantity REAL NOT NULL,
            proof_phash TEXT,
            metadata TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE rea_events (
            event_id INTEGER PRIMARY KEY,
            application_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            agent_id TEXT NOT NULL,
            resource_id TEXT,
            execution_id TEXT NOT NULL,
            langsmith_run_id TEXT,
            evidence_call_ids TEXT NOT NULL,
            payload TEXT NOT NULL,
            prev_hash TEXT NOT NULL,
            record_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE macro_green_finance_panel (
            iso3 TEXT NOT NULL,
            year INTEGER NOT NULL,
            country_name TEXT NOT NULL,
            region TEXT,
            is_africa BOOLEAN NOT NULL,
            findex_account_pct REAL,
            ext_ember_gco2_per_kwh REAL,
            ext_unep_dmc_per_gdp REAL,
            ext_unep_dmc_per_capita REAL,
            axis1_financial_access_score REAL,
            axis2_resource_efficiency_score REAL,
            verigreen_quadrant TEXT NOT NULL,
            PRIMARY KEY (iso3, year)
        );
        CREATE TABLE country_latest_quadrant (
            iso3 TEXT PRIMARY KEY,
            latest_year INTEGER NOT NULL,
            country_name TEXT NOT NULL,
            region TEXT,
            is_africa BOOLEAN NOT NULL,
            findex_account_pct REAL,
            ext_ember_gco2_per_kwh REAL,
            ext_unep_dmc_per_gdp REAL,
            ext_unep_dmc_per_capita REAL,
            axis1_financial_access_score REAL NOT NULL,
            axis2_resource_efficiency_score REAL NOT NULL,
            has_complete_dual_axis_evidence BOOLEAN NOT NULL,
            verigreen_quadrant TEXT NOT NULL,
            quadrant_id TEXT NOT NULL,
            mece_bucket_id TEXT NOT NULL
        );
        CREATE TABLE corporate_sdg12_credit (
            company_id TEXT PRIMARY KEY,
            iso3 TEXT NOT NULL,
            sector TEXT NOT NULL,
            altman_z REAL,
            piotroski_f INTEGER,
            sdg12_aligned BOOLEAN NOT NULL,
            green_efficiency_score REAL
        );
        """
    )
    datasets = load_ontology_datasets(repo_root, rea_events=rea_events)
    if datasets["country_latest_quadrant"]:
        conn.executemany(
            """
            INSERT INTO country_latest_quadrant VALUES (
                :iso3, :latest_year, :country_name, :region, :is_africa,
                :findex_account_pct, :ext_ember_gco2_per_kwh, :ext_unep_dmc_per_gdp,
                :ext_unep_dmc_per_capita, :axis1_financial_access_score,
                :axis2_resource_efficiency_score, :has_complete_dual_axis_evidence,
                :verigreen_quadrant, :quadrant_id, :mece_bucket_id
            )
            """,
            datasets["country_latest_quadrant"],
        )
    if datasets["macro_green_finance_panel"]:
        conn.executemany(
            """
            INSERT INTO macro_green_finance_panel VALUES (
                :iso3, :year, :country_name, :region, :is_africa,
                :findex_account_pct, :ext_ember_gco2_per_kwh, :ext_unep_dmc_per_gdp,
                :ext_unep_dmc_per_capita, :axis1_financial_access_score,
                :axis2_resource_efficiency_score, :verigreen_quadrant
            )
            """,
            datasets["macro_green_finance_panel"],
        )
    if datasets["corporate_sdg12_credit"]:
        conn.executemany(
            """
            INSERT INTO corporate_sdg12_credit VALUES (
                :company_id, :iso3, :sector, :altman_z,
                :piotroski_f, :sdg12_aligned, :green_efficiency_score
            )
            """,
            datasets["corporate_sdg12_credit"],
        )
    if datasets["agents"]:
        conn.executemany(
            """
            INSERT INTO agents VALUES (
                :agent_id, :agent_type, :country_iso3, :industry_isic,
                :display_label, :created_at
            )
            """,
            datasets["agents"],
        )
    if datasets["resources"]:
        conn.executemany(
            """
            INSERT INTO resources VALUES (
                :resource_id, :resource_type, :owner_agent_id, :quantity,
                :proof_phash, :metadata, :created_at
            )
            """,
            datasets["resources"],
        )
    if datasets["rea_events"]:
        conn.executemany(
            """
            INSERT INTO rea_events VALUES (
                :event_id, :application_id, :event_type, :agent_id, :resource_id,
                :execution_id, :langsmith_run_id, :evidence_call_ids,
                :payload, :prev_hash, :record_hash, :created_at
            )
            """,
            datasets["rea_events"],
        )
    conn.commit()
    return conn


def seed_postgres_ontology_tables(database_url: str, repo_root: Path) -> dict[str, int]:
    """Upsert all mutable columns of analytical ontology tables into PostgreSQL 16."""
    datasets = load_ontology_datasets(repo_root)
    engine = create_engine(normalize_postgres_url(database_url), pool_pre_ping=True)
    counts: dict[str, int] = {}
    try:
        with engine.begin() as conn:
            if datasets["country_latest_quadrant"]:
                conn.execute(
                    text(
                        """
                        INSERT INTO country_latest_quadrant (
                            iso3, latest_year, country_name, region, is_africa,
                            findex_account_pct, ext_ember_gco2_per_kwh, ext_unep_dmc_per_gdp,
                            ext_unep_dmc_per_capita, axis1_financial_access_score,
                            axis2_resource_efficiency_score, has_complete_dual_axis_evidence,
                            verigreen_quadrant, quadrant_id, mece_bucket_id
                        ) VALUES (
                            :iso3, :latest_year, :country_name, :region, :is_africa,
                            :findex_account_pct, :ext_ember_gco2_per_kwh, :ext_unep_dmc_per_gdp,
                            :ext_unep_dmc_per_capita, :axis1_financial_access_score,
                            :axis2_resource_efficiency_score, :has_complete_dual_axis_evidence,
                            :verigreen_quadrant, :quadrant_id, :mece_bucket_id
                        )
                        ON CONFLICT (iso3) DO UPDATE SET
                            latest_year = EXCLUDED.latest_year,
                            country_name = EXCLUDED.country_name,
                            region = EXCLUDED.region,
                            is_africa = EXCLUDED.is_africa,
                            findex_account_pct = EXCLUDED.findex_account_pct,
                            ext_ember_gco2_per_kwh = EXCLUDED.ext_ember_gco2_per_kwh,
                            ext_unep_dmc_per_gdp = EXCLUDED.ext_unep_dmc_per_gdp,
                            ext_unep_dmc_per_capita = EXCLUDED.ext_unep_dmc_per_capita,
                            axis1_financial_access_score = EXCLUDED.axis1_financial_access_score,
                            axis2_resource_efficiency_score = EXCLUDED.axis2_resource_efficiency_score,
                            has_complete_dual_axis_evidence = EXCLUDED.has_complete_dual_axis_evidence,
                            verigreen_quadrant = EXCLUDED.verigreen_quadrant,
                            quadrant_id = EXCLUDED.quadrant_id,
                            mece_bucket_id = EXCLUDED.mece_bucket_id
                        """
                    ),
                    datasets["country_latest_quadrant"],
                )
            if datasets["macro_green_finance_panel"]:
                conn.execute(
                    text(
                        """
                        INSERT INTO macro_green_finance_panel (
                            iso3, year, country_name, region, is_africa,
                            findex_account_pct, ext_ember_gco2_per_kwh, ext_unep_dmc_per_gdp,
                            ext_unep_dmc_per_capita, axis1_financial_access_score,
                            axis2_resource_efficiency_score, verigreen_quadrant
                        ) VALUES (
                            :iso3, :year, :country_name, :region, :is_africa,
                            :findex_account_pct, :ext_ember_gco2_per_kwh, :ext_unep_dmc_per_gdp,
                            :ext_unep_dmc_per_capita, :axis1_financial_access_score,
                            :axis2_resource_efficiency_score, :verigreen_quadrant
                        )
                        ON CONFLICT (iso3, year) DO UPDATE SET
                            country_name = EXCLUDED.country_name,
                            region = EXCLUDED.region,
                            is_africa = EXCLUDED.is_africa,
                            findex_account_pct = EXCLUDED.findex_account_pct,
                            ext_ember_gco2_per_kwh = EXCLUDED.ext_ember_gco2_per_kwh,
                            ext_unep_dmc_per_gdp = EXCLUDED.ext_unep_dmc_per_gdp,
                            ext_unep_dmc_per_capita = EXCLUDED.ext_unep_dmc_per_capita,
                            axis1_financial_access_score = EXCLUDED.axis1_financial_access_score,
                            axis2_resource_efficiency_score = EXCLUDED.axis2_resource_efficiency_score,
                            verigreen_quadrant = EXCLUDED.verigreen_quadrant
                        """
                    ),
                    datasets["macro_green_finance_panel"],
                )
            if datasets["corporate_sdg12_credit"]:
                conn.execute(
                    text(
                        """
                        INSERT INTO corporate_sdg12_credit (
                            company_id, iso3, sector, altman_z,
                            piotroski_f, sdg12_aligned, green_efficiency_score
                        ) VALUES (
                            :company_id, :iso3, :sector, :altman_z,
                            :piotroski_f, :sdg12_aligned, :green_efficiency_score
                        )
                        ON CONFLICT (company_id) DO UPDATE SET
                            iso3 = EXCLUDED.iso3,
                            sector = EXCLUDED.sector,
                            altman_z = EXCLUDED.altman_z,
                            piotroski_f = EXCLUDED.piotroski_f,
                            sdg12_aligned = EXCLUDED.sdg12_aligned,
                            green_efficiency_score = EXCLUDED.green_efficiency_score
                        """
                    ),
                    datasets["corporate_sdg12_credit"],
                )
        counts = {
            "country_latest_quadrant": len(datasets["country_latest_quadrant"]),
            "macro_green_finance_panel": len(datasets["macro_green_finance_panel"]),
            "corporate_sdg12_credit": len(datasets["corporate_sdg12_credit"]),
        }
    finally:
        engine.dispose()
    return counts


def _default_sql_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "sql"


def _default_repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file() and (parent / "data").is_dir():
            return parent
    return Path.cwd().resolve()


def apply_postgres_schema(
    database_url: str,
    sql_dir: Path | None = None,
    *,
    apply_ro_role: bool = True,
) -> tuple[str, ...]:
    """Execute schema.sql and ontology_readonly_role.sql idempotently against Neon/Postgres."""
    resolved_sql_dir = (sql_dir or _default_sql_dir()).resolve()
    filenames = ["schema.sql"]
    if apply_ro_role:
        filenames.append("ontology_readonly_role.sql")
    libpq_url = normalize_postgres_url(database_url, driver=None)
    applied: list[str] = []
    with psycopg.connect(libpq_url, autocommit=True) as conn, conn.cursor() as cur:
        for name in filenames:
            sql_path = resolved_sql_dir / name
            if not sql_path.is_file():
                raise FileNotFoundError(f"Required schema SQL file missing: {sql_path}")
            cur.execute(sql_path.read_text(encoding="utf-8"))
            applied.append(name)
    return tuple(applied)


def init_and_seed_postgres(
    database_url: str,
    repo_root: Path,
    *,
    apply_schema: bool = True,
    apply_ro_role: bool = True,
    seed: bool = True,
    sql_dir: Path | None = None,
) -> dict[str, Any]:
    """Initialize Neon/Postgres schema and upsert all analytical ontology tables."""
    applied_scripts: tuple[str, ...] = ()
    if apply_schema:
        applied_scripts = apply_postgres_schema(
            database_url,
            sql_dir=sql_dir,
            apply_ro_role=apply_ro_role,
        )
    seeded_counts: dict[str, int] = {}
    if seed:
        seeded_counts = seed_postgres_ontology_tables(database_url, repo_root)
    return {
        "applied_scripts": list(applied_scripts),
        "seeded_counts": seeded_counts,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint to initialize schema.sql, ontology role, and seed ontology tables on Neon/Postgres."""
    parser = argparse.ArgumentParser(
        description="Initialize VeriGreen PostgreSQL + pgvector schema and seed analytical ontology tables.",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="Target PostgreSQL URL (defaults to DATABASE_URL_UNPOOLED then DATABASE_URL).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Repository root containing data/processed/country_latest_quadrant.json.",
    )
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="Apply schema/role SQL without seeding analytical rows.",
    )
    parser.add_argument(
        "--skip-schema",
        action="store_true",
        help="Skip schema/role DDL and only upsert analytical rows.",
    )
    parser.add_argument(
        "--skip-ro-role",
        action="store_true",
        help="Skip ontology_readonly_role.sql during schema initialization.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    db_url = args.database_url or os.getenv("DATABASE_URL_UNPOOLED") or os.getenv("DATABASE_URL")
    if not db_url:
        print(
            "Error: pass --database-url or set DATABASE_URL_UNPOOLED / DATABASE_URL.",
            file=sys.stderr,
        )
        return 2

    repo_root = (args.repo_root or _default_repo_root()).resolve()
    result = init_and_seed_postgres(
        db_url,
        repo_root,
        apply_schema=not args.skip_schema,
        apply_ro_role=not args.skip_ro_role,
        seed=not args.schema_only,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
