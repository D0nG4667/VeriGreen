"""Unit tests for Neon Managed PostgreSQL URL normalization, SQL hygiene, and CLI seeding."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from verigreen_db.seed_ontology import (
    apply_postgres_schema,
    init_and_seed_postgres,
)
from verigreen_db.seed_ontology import (
    main as seed_main,
)
from verigreen_db.session import normalize_postgres_url

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_normalize_postgres_url_variants() -> None:
    neon_pg = "postgresql://neondb_owner:example@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    assert normalize_postgres_url(neon_pg) == (
        "postgresql+psycopg://neondb_owner:example@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )

    legacy_scheme = "postgres://user:password@ep-demo.aws.neon.tech/neondb?sslmode=require"
    assert normalize_postgres_url(legacy_scheme) == (
        "postgresql+psycopg://user:password@ep-demo.aws.neon.tech/neondb?sslmode=require"
    )

    postgres_plus = "postgres+asyncpg://user:password@ep-demo.aws.neon.tech/neondb?sslmode=require"
    assert normalize_postgres_url(postgres_plus) == (
        "postgresql+psycopg://user:password@ep-demo.aws.neon.tech/neondb?sslmode=require"
    )

    already_psycopg = "postgresql+psycopg://user:test@localhost:5432/verigreen?sslmode=disable"
    assert normalize_postgres_url(already_psycopg) == already_psycopg

    libpq_form = normalize_postgres_url(already_psycopg, driver=None)
    assert libpq_form == "postgresql://user:test@localhost:5432/verigreen?sslmode=disable"

    assert normalize_postgres_url("sqlite+aiosqlite:///tmp.db") == "sqlite+aiosqlite:///tmp.db"

    with pytest.raises(ValueError, match="empty"):
        normalize_postgres_url("   ")


def test_neon_ontology_readonly_role_sql_hygiene() -> None:
    sql_path = REPO_ROOT / "packages" / "verigreen-db" / "sql" / "ontology_readonly_role.sql"
    sql_text = sql_path.read_text(encoding="utf-8")

    assert "current_database()" in sql_text
    assert "GRANT CONNECT ON DATABASE verigreen" not in sql_text
    assert "insufficient_privilege" in sql_text
    assert "default_transaction_read_only = on" in sql_text
    assert "statement_timeout = '15s'" in sql_text


def test_apply_schema_and_cli_seeder(monkeypatch: pytest.MonkeyPatch) -> None:
    executed_sql: list[str] = []
    connected_urls: list[str] = []

    class _FakeCursor:
        def __enter__(self) -> _FakeCursor:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def execute(self, sql: str) -> None:
            executed_sql.append(sql)

    class _FakeConn:
        def __enter__(self) -> _FakeConn:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def cursor(self) -> _FakeCursor:
            return _FakeCursor()

    def _fake_connect(conninfo: str, *, autocommit: bool = False) -> _FakeConn:
        assert autocommit is True
        connected_urls.append(conninfo)
        return _FakeConn()

    monkeypatch.setattr("verigreen_db.seed_ontology.psycopg.connect", _fake_connect)

    applied = apply_postgres_schema(
        "postgresql+psycopg://user:test@ep-demo.aws.neon.tech/neondb?sslmode=require"
    )
    assert applied == ("schema.sql", "ontology_readonly_role.sql")
    assert connected_urls == ["postgresql://user:test@ep-demo.aws.neon.tech/neondb?sslmode=require"]
    assert len(executed_sql) == 2
    assert "CREATE EXTENSION IF NOT EXISTS vector" in executed_sql[0]
    assert "current_database()" in executed_sql[1]

    fake_seed_calls: list[tuple[str, Path]] = []

    def _fake_seed(url: str, root: Path) -> dict[str, int]:
        fake_seed_calls.append((url, root))
        return {"country_latest_quadrant": 231}

    monkeypatch.setattr("verigreen_db.seed_ontology.seed_postgres_ontology_tables", _fake_seed)

    summary = init_and_seed_postgres(
        "postgres://user:test@ep-demo.aws.neon.tech/neondb?sslmode=require",
        REPO_ROOT,
    )
    assert summary["applied_scripts"] == ["schema.sql", "ontology_readonly_role.sql"]
    assert summary["seeded_counts"] == {"country_latest_quadrant": 231}

    monkeypatch.setenv(
        "DATABASE_URL_UNPOOLED",
        "postgresql://user:test@ep-direct.aws.neon.tech/neondb?sslmode=require",
    )
    assert seed_main(["--schema-only", "--repo-root", str(REPO_ROOT)]) == 0
    assert (
        connected_urls[-1]
        == "postgresql://user:test@ep-direct.aws.neon.tech/neondb?sslmode=require"
    )

    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert seed_main(["--repo-root", str(REPO_ROOT)]) == 2
