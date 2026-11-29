"""Unit tests for InMemory and PostgreSQL+pgvector REA ledger repositories."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from verigreen_db.repositories import (
    InMemoryREALedgerRepository,
    PostgresREALedgerRepository,
)


class _ScalarResult:
    def __init__(self, value: Any) -> None:
        self._val = value

    def scalar_one(self) -> Any:
        return self._val

    def scalar_one_or_none(self) -> Any:
        return self._val


class _MappingsResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> _MappingsResult:
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows


class _FakeAsyncSession:
    def __init__(self, log: list[str], stored_rows: list[dict[str, Any]]) -> None:
        self._log = log
        self._stored = stored_rows

    async def __aenter__(self) -> _FakeAsyncSession:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    def begin(self) -> _FakeAsyncSession:
        return self

    async def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> Any:
        sql = str(stmt)
        self._log.append(sql)
        p = params or {}
        if "SELECT pg_advisory_xact_lock" in sql:
            return _ScalarResult(None)
        if "SELECT record_hash FROM rea_events" in sql:
            prev = self._stored[-1]["record_hash"] if self._stored else None
            return _ScalarResult(prev)
        if "INSERT INTO rea_events" in sql:
            eid = len(self._stored) + 1
            self._stored.append(
                {
                    "event_id": eid,
                    "application_id": p["application_id"],
                    "event_type": p["event_type"],
                    "agent_id": p["agent_id"],
                    "resource_id": p["resource_id"],
                    "execution_id": p["execution_id"],
                    "langsmith_run_id": p["langsmith_run_id"],
                    "evidence_call_ids": p["evidence_call_ids"],
                    "payload": json.loads(p["payload"]),
                    "prev_hash": p["prev_hash"],
                    "record_hash": p["record_hash"],
                    "created_at": datetime.now(UTC),
                }
            )
            return _ScalarResult(eid)
        if "FROM rea_events" in sql:
            return _MappingsResult(list(self._stored))
        if "proof_embedding <=>" in sql:
            return _ScalarResult(0.95)
        if "WHERE proof_phash = :proof_phash" in sql:
            return _ScalarResult(None)
        return _ScalarResult(None)


def test_inmemory_repo_edge_cases_and_atomic_phash() -> None:
    repo = InMemoryREALedgerRepository()
    assert repo.verify_ledger("missing_app").valid is False
    assert repo.verify_ledger("missing_app").reason == "unknown_application_id:missing_app"

    ev = repo.append_event(
        application_id="app_1",
        event_type="INGESTED",
        agent_id="a1",
        execution_id="ex1",
        evidence_call_ids=["ex1"],
        payload={"ok": True},
    )
    assert repo.verify_ledger("app_1").valid is True

    missing_tamper = repo.simulate_tamper(target_event_id=9999)
    assert missing_tamper["tampered"] is False
    assert missing_tamper["reason"] == "target_event_id_not_found"
    assert missing_tamper["live_ledger_intact"] is True

    # Atomic check_and_register blocks immediate reuse across applications
    dup1, _ = repo.check_and_register_proof_phash(
        "hash_abc", embedding=[1.0, 0.0, 0.0], current_application_id="app_1"
    )
    assert dup1 is False
    dup2, sim2 = repo.check_and_register_proof_phash(
        "hash_other", embedding=[0.99, 0.05, 0.0], current_application_id="app_2"
    )
    assert dup2 is True
    assert sim2 > 0.92
    assert ev.event_id == 1


def test_postgres_repo_protocol_advisory_lock_and_pgvector_sql(monkeypatch: Any) -> None:
    sql_log: list[str] = []
    stored_rows: list[dict[str, Any]] = []

    class _DummyEngine:
        pass

    repo = PostgresREALedgerRepository(_DummyEngine())  # type: ignore[arg-type]
    monkeypatch.setattr(repo, "_sessionmaker", lambda: _FakeAsyncSession(sql_log, stored_rows))

    ev = repo.append_event(
        application_id="app_pg_1",
        event_type="INGESTED",
        agent_id="agent_pg_1",
        resource_id="res_pg_1",
        execution_id="exec_pg_1",
        evidence_call_ids=["exec_pg_1"],
        payload={"amount_usd": 1200},
    )
    assert ev.event_id == 1
    assert any("pg_advisory_xact_lock" in s for s in sql_log)
    assert any("INSERT INTO resources" in s for s in sql_log)

    audit = repo.verify_ledger("app_pg_1")
    assert audit.valid is True
    assert audit.checked_count == 1

    tamper = repo.simulate_tamper(target_event_id=1)
    assert tamper["tampered"] is True
    assert tamper["chain_valid"] is False
    assert tamper["live_ledger_intact"] is True

    is_dup, sim = repo.check_and_register_proof_phash(
        None, embedding=[0.5, 0.5, 0.0], current_application_id="app_pg_2"
    )
    assert is_dup is True
    assert sim == 0.95
    assert any("INTERVAL '72 hours'" in s and "<=>" in s for s in sql_log)
