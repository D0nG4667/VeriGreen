"""PostgreSQL 16 + pgvector REA persistence and in-memory cryptographic ledger."""

from __future__ import annotations

from verigreen_db.repositories import (
    InMemoryREALedgerRepository,
    PostgresREALedgerRepository,
    REALedgerRepository,
    StoredREAEvent,
)
from verigreen_db.seed_ontology import (
    apply_postgres_schema,
    build_inmemory_sqlite_mirror,
    init_and_seed_postgres,
    load_ontology_datasets,
    seed_postgres_ontology_tables,
)
from verigreen_db.session import (
    check_db_connectivity,
    create_async_engine_from_url,
    create_sessionmaker,
    normalize_postgres_url,
)

__all__ = [
    "InMemoryREALedgerRepository",
    "PostgresREALedgerRepository",
    "REALedgerRepository",
    "StoredREAEvent",
    "apply_postgres_schema",
    "build_inmemory_sqlite_mirror",
    "check_db_connectivity",
    "create_async_engine_from_url",
    "create_sessionmaker",
    "init_and_seed_postgres",
    "load_ontology_datasets",
    "normalize_postgres_url",
    "seed_postgres_ontology_tables",
]
