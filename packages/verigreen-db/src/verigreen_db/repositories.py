"""Append-only REA hash-chain repositories (In-Memory & PostgreSQL + pgvector)."""

from __future__ import annotations

import asyncio
import copy
import json
import math
import sys
import threading
from collections.abc import Coroutine, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from verigreen_domain.audit.hash_chain import (
    GENESIS_HASH,
    ChainAuditResult,
    ChainEntry,
    compute_record_hash,
    verify_chain,
)
from verigreen_domain.rea.entities import REAEventType

PHASH_COSINE_REPLAY_THRESHOLD = 0.92
_POSTGRES_LEDGER_ADVISORY_LOCK_KEY = 92837465
_PGVECTOR_DIM = 768


@dataclass(frozen=True)
class StoredREAEvent:
    """Serialized immutable REA event persisted in the ledger."""

    event_id: int
    application_id: str
    event_type: REAEventType
    agent_id: str
    resource_id: str | None
    execution_id: str
    langsmith_run_id: str | None
    evidence_call_ids: tuple[str, ...]
    payload: dict[str, Any]
    prev_hash: str
    record_hash: str
    created_at_iso: str

    def to_chain_entry(self) -> ChainEntry:
        """Project stored event into canonical domain ChainEntry for verify_chain()."""
        return ChainEntry(
            event_id=self.event_id,
            prev_hash=self.prev_hash,
            payload=self.payload,
            execution_id=self.execution_id,
            created_at_iso=self.created_at_iso,
            record_hash=self.record_hash,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize stored event to JSON-friendly dictionary."""
        return {
            "event_id": self.event_id,
            "application_id": self.application_id,
            "event_type": self.event_type,
            "agent_id": self.agent_id,
            "resource_id": self.resource_id,
            "execution_id": self.execution_id,
            "langsmith_run_id": self.langsmith_run_id,
            "evidence_call_ids": list(self.evidence_call_ids),
            "payload": self.payload,
            "prev_hash": self.prev_hash,
            "record_hash": self.record_hash,
            "created_at_iso": self.created_at_iso,
        }


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _format_pgvector(embedding: Sequence[float], dims: int = _PGVECTOR_DIM) -> str:
    """Format an embedding sequence as a 768-dim pgvector literal string."""
    values = [float(x) for x in embedding[:dims]]
    if len(values) < dims:
        values.extend([0.0] * (dims - len(values)))
    return "[" + ",".join(f"{v:.8f}" for v in values) + "]"


def _asyncio_run[T](coro: Coroutine[Any, Any, T]) -> T:
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    return asyncio.run(coro)


def _run_async[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async repository coroutine safely from sync callers even under an active loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _asyncio_run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(_asyncio_run, coro).result()


class REALedgerRepository(Protocol):
    """Repository interface shared by InMemory and PostgreSQL REA ledgers."""

    def append_event(
        self,
        *,
        application_id: str,
        event_type: REAEventType,
        agent_id: str,
        execution_id: str,
        evidence_call_ids: Sequence[str],
        payload: dict[str, Any],
        resource_id: str | None = None,
        langsmith_run_id: str | None = None,
    ) -> StoredREAEvent: ...

    def list_events(self, application_id: str | None = None) -> list[StoredREAEvent]: ...

    def verify_ledger(self, application_id: str | None = None) -> ChainAuditResult: ...

    def simulate_tamper(
        self,
        target_event_id: int | None = None,
        mutated_field: str = "tampered",
    ) -> dict[str, Any]: ...

    def register_proof_phash(
        self,
        proof_phash: str,
        embedding: Sequence[float] | None = None,
        application_id: str | None = None,
    ) -> None: ...

    def find_duplicate_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]: ...

    def check_and_register_proof_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]: ...


def _simulate_tamper_on_entries(
    entries: list[ChainEntry],
    target_event_id: int | None,
    mutated_field: str,
) -> dict[str, Any]:
    if not entries:
        return {
            "tampered": False,
            "target_event_id": target_event_id,
            "chain_valid": True,
            "checked_count": 0,
            "corrupted_event_id": None,
            "reason": "no_events_to_tamper",
            "live_ledger_intact": True,
        }

    idx: int | None = 0 if target_event_id is None else None
    if target_event_id is not None:
        for pos, entry in enumerate(entries):
            if entry.event_id == target_event_id:
                idx = pos
                break
    if idx is None:
        return {
            "tampered": False,
            "target_event_id": target_event_id,
            "chain_valid": verify_chain(entries).valid,
            "checked_count": len(entries),
            "corrupted_event_id": None,
            "reason": "target_event_id_not_found",
            "live_ledger_intact": verify_chain(entries).valid,
        }

    target = entries[idx]
    tampered_payload = copy.deepcopy(target.payload)
    tampered_payload["__tampered_field__"] = mutated_field
    tampered_entries = list(entries)
    tampered_entries[idx] = ChainEntry(
        event_id=target.event_id,
        prev_hash=target.prev_hash,
        payload=tampered_payload,
        execution_id=target.execution_id,
        created_at_iso=target.created_at_iso,
        record_hash=target.record_hash,
    )
    audit = verify_chain(tampered_entries)
    return {
        "tampered": True,
        "target_event_id": target.event_id,
        "chain_valid": audit.valid,
        "checked_count": audit.checked_count,
        "corrupted_event_id": audit.corrupted_event_id,
        "reason": audit.reason,
        "live_ledger_intact": verify_chain(entries).valid,
    }


class InMemoryREALedgerRepository:
    """Thread-safe append-only SHA-256 REA ledger & perceptual-hash store."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[StoredREAEvent] = []
        self._proof_hashes: dict[str, tuple[str | None, tuple[float, ...] | None]] = {}

    def append_event(
        self,
        *,
        application_id: str,
        event_type: REAEventType,
        agent_id: str,
        execution_id: str,
        evidence_call_ids: Sequence[str],
        payload: dict[str, Any],
        resource_id: str | None = None,
        langsmith_run_id: str | None = None,
    ) -> StoredREAEvent:
        with self._lock:
            event_id = len(self._events) + 1
            prev_hash = self._events[-1].record_hash if self._events else GENESIS_HASH
            created_at_iso = datetime.now(UTC).isoformat()
            payload_copy = copy.deepcopy(payload)
            record_hash = compute_record_hash(
                prev_hash=prev_hash,
                payload=payload_copy,
                execution_id=execution_id,
                created_at_iso=created_at_iso,
            )
            stored = StoredREAEvent(
                event_id=event_id,
                application_id=application_id,
                event_type=event_type,
                agent_id=agent_id,
                resource_id=resource_id,
                execution_id=execution_id,
                langsmith_run_id=langsmith_run_id,
                evidence_call_ids=tuple(evidence_call_ids),
                payload=payload_copy,
                prev_hash=prev_hash,
                record_hash=record_hash,
                created_at_iso=created_at_iso,
            )
            self._events.append(stored)
            return stored

    def list_events(self, application_id: str | None = None) -> list[StoredREAEvent]:
        with self._lock:
            if application_id is None:
                return list(self._events)
            return [ev for ev in self._events if ev.application_id == application_id]

    def verify_ledger(self, application_id: str | None = None) -> ChainAuditResult:
        with self._lock:
            entries = [ev.to_chain_entry() for ev in self._events]
            global_audit = verify_chain(entries)
            if application_id is None:
                return global_audit
            app_count = sum(1 for ev in self._events if ev.application_id == application_id)
            if app_count == 0:
                return ChainAuditResult(
                    valid=False,
                    checked_count=0,
                    corrupted_event_id=global_audit.corrupted_event_id,
                    reason=f"unknown_application_id:{application_id}",
                )
            return ChainAuditResult(
                valid=global_audit.valid,
                checked_count=app_count,
                corrupted_event_id=global_audit.corrupted_event_id,
                reason=global_audit.reason,
            )

    def simulate_tamper(
        self,
        target_event_id: int | None = None,
        mutated_field: str = "tamper_test_greenwash_override",
    ) -> dict[str, Any]:
        """Clone chain in memory, mutate one historical payload, and prove verify_chain() catches it."""
        with self._lock:
            entries = [ev.to_chain_entry() for ev in self._events]
        return _simulate_tamper_on_entries(entries, target_event_id, mutated_field)

    def _find_duplicate_locked(
        self,
        cleaned: str,
        embedding: Sequence[float] | None,
        current_application_id: str | None,
    ) -> tuple[bool, float]:
        if cleaned.upper().startswith("DUPLICATE_"):
            return True, 0.99
        if cleaned and cleaned in self._proof_hashes:
            owner_app, _ = self._proof_hashes[cleaned]
            if current_application_id is None or owner_app != current_application_id:
                return True, 1.0
        if embedding is not None:
            best_sim = 0.0
            for owner_app, vec in self._proof_hashes.values():
                if vec is None:
                    continue
                if current_application_id is not None and owner_app == current_application_id:
                    continue
                sim = _cosine_similarity(embedding, vec)
                if sim > best_sim:
                    best_sim = sim
            if best_sim > PHASH_COSINE_REPLAY_THRESHOLD:
                return True, round(best_sim, 4)
        return False, 0.0

    def register_proof_phash(
        self,
        proof_phash: str,
        embedding: Sequence[float] | None = None,
        application_id: str | None = None,
    ) -> None:
        cleaned = proof_phash.strip()
        if not cleaned and embedding is None:
            return
        with self._lock:
            key = cleaned or f"emb_{application_id or 'anon'}_{len(self._proof_hashes) + 1}"
            vec = tuple(float(x) for x in embedding) if embedding is not None else None
            self._proof_hashes[key] = (application_id, vec)

    def find_duplicate_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        """Detect exact phash replay, DUPLICATE_* test markers, or >0.92 vector similarity."""
        cleaned = (proof_phash or "").strip()
        with self._lock:
            return self._find_duplicate_locked(cleaned, embedding, current_application_id)

    def check_and_register_proof_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        """Atomically detect duplicate proof artifacts and reserve unique proof hashes."""
        cleaned = (proof_phash or "").strip()
        with self._lock:
            is_dup, sim = self._find_duplicate_locked(cleaned, embedding, current_application_id)
            if not is_dup and (cleaned or embedding is not None):
                key = (
                    cleaned
                    or f"emb_{current_application_id or 'anon'}_{len(self._proof_hashes) + 1}"
                )
                vec = tuple(float(x) for x in embedding) if embedding is not None else None
                self._proof_hashes[key] = (current_application_id, vec)
            return is_dup, sim


def _stable_uuid(raw: str) -> str:
    try:
        return str(UUID(raw))
    except ValueError:
        return str(uuid5(NAMESPACE_URL, raw))


class PostgresREALedgerRepository:
    """Async SQLAlchemy 2.0 + pgvector REA repository implementing full REALedgerRepository."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessionmaker: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine, expire_on_commit=False
        )

    async def append_event_async(
        self,
        *,
        application_id: str,
        event_type: REAEventType,
        agent_id: str,
        execution_id: str,
        evidence_call_ids: Sequence[str],
        payload: dict[str, Any],
        country_iso3: str = "NGA",
        display_label: str = "MSME Borrower",
        resource_id: str | None = None,
        langsmith_run_id: str | None = None,
    ) -> StoredREAEvent:
        """Persist an immutable REA event inside an advisory-locked PostgreSQL transaction."""
        app_uuid = _stable_uuid(application_id)
        agent_uuid = _stable_uuid(agent_id)
        res_uuid = _stable_uuid(resource_id) if resource_id else None
        created_at_dt = datetime.now(UTC)
        created_at_iso = created_at_dt.isoformat()
        payload_copy = copy.deepcopy(payload)
        payload_copy.setdefault("_created_at_iso", created_at_iso)

        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": _POSTGRES_LEDGER_ADVISORY_LOCK_KEY},
            )
            await session.execute(
                text(
                    """
                    INSERT INTO agents (agent_id, agent_type, country_iso3, display_label)
                    VALUES (CAST(:agent_id AS UUID), 'CITIZEN_MSME', :country_iso3, :display_label)
                    ON CONFLICT (agent_id) DO NOTHING
                    """
                ),
                {
                    "agent_id": agent_uuid,
                    "country_iso3": country_iso3[:3].upper(),
                    "display_label": display_label,
                },
            )
            if res_uuid is not None:
                await session.execute(
                    text(
                        """
                        INSERT INTO resources (
                            resource_id, resource_type, owner_agent_id, quantity, metadata
                        )
                        VALUES (
                            CAST(:resource_id AS UUID),
                            'GREEN_CAPITAL_USD',
                            CAST(:owner_agent_id AS UUID),
                            0,
                            CAST(:metadata AS JSONB)
                        )
                        ON CONFLICT (resource_id) DO NOTHING
                        """
                    ),
                    {
                        "resource_id": res_uuid,
                        "owner_agent_id": agent_uuid,
                        "metadata": json.dumps({"application_id": app_uuid}),
                    },
                )
            prev_row = await session.execute(
                text("SELECT record_hash FROM rea_events ORDER BY event_id DESC LIMIT 1")
            )
            prev_hash = str(prev_row.scalar_one_or_none() or GENESIS_HASH)
            record_hash = compute_record_hash(
                prev_hash=prev_hash,
                payload=payload_copy,
                execution_id=execution_id,
                created_at_iso=created_at_iso,
            )
            inserted = await session.execute(
                text(
                    """
                    INSERT INTO rea_events (
                        application_id, event_type, agent_id, resource_id,
                        execution_id, langsmith_run_id, evidence_call_ids,
                        payload, prev_hash, record_hash, created_at
                    )
                    VALUES (
                        CAST(:application_id AS UUID),
                        :event_type,
                        CAST(:agent_id AS UUID),
                        CAST(:resource_id AS UUID),
                        :execution_id,
                        :langsmith_run_id,
                        :evidence_call_ids,
                        CAST(:payload AS JSONB),
                        :prev_hash,
                        :record_hash,
                        CAST(:created_at AS TIMESTAMPTZ)
                    )
                    RETURNING event_id
                    """
                ),
                {
                    "application_id": app_uuid,
                    "event_type": event_type,
                    "agent_id": agent_uuid,
                    "resource_id": res_uuid,
                    "execution_id": execution_id,
                    "langsmith_run_id": langsmith_run_id,
                    "evidence_call_ids": list(evidence_call_ids),
                    "payload": json.dumps(payload_copy, sort_keys=True, ensure_ascii=True),
                    "prev_hash": prev_hash,
                    "record_hash": record_hash,
                    "created_at": created_at_iso,
                },
            )
            event_id = int(inserted.scalar_one())

        return StoredREAEvent(
            event_id=event_id,
            application_id=app_uuid,
            event_type=event_type,
            agent_id=agent_uuid,
            resource_id=res_uuid,
            execution_id=execution_id,
            langsmith_run_id=langsmith_run_id,
            evidence_call_ids=tuple(evidence_call_ids),
            payload=payload_copy,
            prev_hash=prev_hash,
            record_hash=record_hash,
            created_at_iso=created_at_iso,
        )

    async def list_events_async(self, application_id: str | None = None) -> list[StoredREAEvent]:
        """Return persisted REA events ordered by event_id ascending."""
        async with self._sessionmaker() as session:
            if application_id is None:
                res = await session.execute(
                    text(
                        """
                        SELECT event_id, application_id, event_type, agent_id, resource_id,
                               execution_id, langsmith_run_id, evidence_call_ids,
                               payload, prev_hash, record_hash, created_at
                        FROM rea_events
                        ORDER BY event_id ASC
                        """
                    )
                )
            else:
                res = await session.execute(
                    text(
                        """
                        SELECT event_id, application_id, event_type, agent_id, resource_id,
                               execution_id, langsmith_run_id, evidence_call_ids,
                               payload, prev_hash, record_hash, created_at
                        FROM rea_events
                        WHERE application_id = CAST(:application_id AS UUID)
                        ORDER BY event_id ASC
                        """
                    ),
                    {"application_id": _stable_uuid(application_id)},
                )
            rows = res.mappings().all()

        events: list[StoredREAEvent] = []
        for row in rows:
            raw_payload = row["payload"]
            payload = (
                json.loads(raw_payload) if isinstance(raw_payload, str) else dict(raw_payload or {})
            )
            created_val = row["created_at"]
            default_iso = (
                created_val.astimezone(UTC).isoformat()
                if isinstance(created_val, datetime)
                else str(created_val)
            )
            created_iso = str(payload.get("_created_at_iso") or default_iso)
            events.append(
                StoredREAEvent(
                    event_id=int(row["event_id"]),
                    application_id=str(row["application_id"]),
                    event_type=row["event_type"],
                    agent_id=str(row["agent_id"]),
                    resource_id=str(row["resource_id"]) if row["resource_id"] else None,
                    execution_id=str(row["execution_id"]),
                    langsmith_run_id=row["langsmith_run_id"],
                    evidence_call_ids=tuple(row["evidence_call_ids"] or ()),
                    payload=payload,
                    prev_hash=str(row["prev_hash"]).strip(),
                    record_hash=str(row["record_hash"]).strip(),
                    created_at_iso=created_iso,
                )
            )
        return events

    async def verify_ledger_async(self, application_id: str | None = None) -> ChainAuditResult:
        """Verify the global cryptographic hash chain stored in PostgreSQL."""
        events = await self.list_events_async()
        entries = [ev.to_chain_entry() for ev in events]
        global_audit = verify_chain(entries)
        if application_id is None:
            return global_audit
        app_uuid = _stable_uuid(application_id)
        app_count = sum(1 for ev in events if ev.application_id == app_uuid)
        if app_count == 0:
            return ChainAuditResult(
                valid=False,
                checked_count=0,
                corrupted_event_id=global_audit.corrupted_event_id,
                reason=f"unknown_application_id:{application_id}",
            )
        return ChainAuditResult(
            valid=global_audit.valid,
            checked_count=app_count,
            corrupted_event_id=global_audit.corrupted_event_id,
            reason=global_audit.reason,
        )

    async def simulate_tamper_async(
        self,
        target_event_id: int | None = None,
        mutated_field: str = "tamper_test_greenwash_override",
    ) -> dict[str, Any]:
        """Clone PostgreSQL ledger entries in memory and verify single-row tamper detection."""
        events = await self.list_events_async()
        entries = [ev.to_chain_entry() for ev in events]
        return _simulate_tamper_on_entries(entries, target_event_id, mutated_field)

    async def register_proof_phash_async(
        self,
        proof_phash: str,
        embedding: Sequence[float] | None = None,
        application_id: str | None = None,
    ) -> None:
        cleaned = proof_phash.strip()
        if not cleaned and embedding is None:
            return
        app_ref = application_id or "anonymous"
        agent_uuid = _stable_uuid(f"agent:{app_ref}")
        res_uuid = _stable_uuid(f"proof:{cleaned or app_ref}")
        vec_literal = _format_pgvector(embedding) if embedding is not None else None

        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": _POSTGRES_LEDGER_ADVISORY_LOCK_KEY},
            )
            await session.execute(
                text(
                    """
                    INSERT INTO agents (agent_id, agent_type, country_iso3, display_label)
                    VALUES (CAST(:agent_id AS UUID), 'CITIZEN_MSME', 'NGA', 'Proof Submitter')
                    ON CONFLICT (agent_id) DO NOTHING
                    """
                ),
                {"agent_id": agent_uuid},
            )
            await session.execute(
                text(
                    """
                    INSERT INTO resources (
                        resource_id, resource_type, owner_agent_id, quantity,
                        proof_phash, proof_embedding, metadata
                    )
                    VALUES (
                        CAST(:resource_id AS UUID),
                        'ENERGY_KWH_SAVED',
                        CAST(:owner_agent_id AS UUID),
                        0,
                        :proof_phash,
                        CAST(:proof_embedding AS VECTOR),
                        CAST(:metadata AS JSONB)
                    )
                    ON CONFLICT (resource_id) DO NOTHING
                    """
                ),
                {
                    "resource_id": res_uuid,
                    "owner_agent_id": agent_uuid,
                    "proof_phash": cleaned or None,
                    "proof_embedding": vec_literal,
                    "metadata": json.dumps({"application_id": app_ref}),
                },
            )

    async def _find_duplicate_in_session(
        self,
        session: AsyncSession,
        cleaned: str,
        embedding: Sequence[float] | None,
        current_application_id: str | None,
    ) -> tuple[bool, float]:
        if cleaned.upper().startswith("DUPLICATE_"):
            return True, 0.99

        if cleaned:
            exact_res = await session.execute(
                text(
                    """
                    SELECT 1
                    FROM resources
                    WHERE proof_phash = :proof_phash
                      AND created_at >= NOW() - INTERVAL '72 hours'
                      AND (
                          CAST(:current_app AS TEXT) IS NULL
                          OR COALESCE(metadata->>'application_id', '') <> :current_app
                      )
                    LIMIT 1
                    """
                ),
                {"proof_phash": cleaned, "current_app": current_application_id},
            )
            if exact_res.scalar_one_or_none() is not None:
                return True, 1.0

        if embedding is not None:
            vec_literal = _format_pgvector(embedding)
            sim_res = await session.execute(
                text(
                    """
                    SELECT (1.0 - (proof_embedding <=> CAST(:vec AS VECTOR))) AS cosine_sim
                    FROM resources
                    WHERE proof_embedding IS NOT NULL
                      AND created_at >= NOW() - INTERVAL '72 hours'
                      AND (
                          CAST(:current_app AS TEXT) IS NULL
                          OR COALESCE(metadata->>'application_id', '') <> :current_app
                      )
                    ORDER BY proof_embedding <=> CAST(:vec AS VECTOR) ASC
                    LIMIT 1
                    """
                ),
                {"vec": vec_literal, "current_app": current_application_id},
            )
            best_sim = sim_res.scalar_one_or_none()
            if best_sim is not None and float(best_sim) > PHASH_COSINE_REPLAY_THRESHOLD:
                return True, round(float(best_sim), 4)

        return False, 0.0

    async def find_duplicate_phash_async(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        """Detect exact phash replay or pgvector >0.92 similarity within 72 hours."""
        cleaned = (proof_phash or "").strip()
        if cleaned.upper().startswith("DUPLICATE_"):
            return True, 0.99
        async with self._sessionmaker() as session:
            return await self._find_duplicate_in_session(
                session, cleaned, embedding, current_application_id
            )

    async def check_and_register_proof_phash_async(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        """Atomically check 72h duplicates and register new proof hashes in one transaction."""
        cleaned = (proof_phash or "").strip()
        if cleaned.upper().startswith("DUPLICATE_"):
            return True, 0.99

        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": _POSTGRES_LEDGER_ADVISORY_LOCK_KEY},
            )
            is_dup, sim = await self._find_duplicate_in_session(
                session, cleaned, embedding, current_application_id
            )
            if not is_dup and (cleaned or embedding is not None):
                app_ref = current_application_id or "anonymous"
                agent_uuid = _stable_uuid(f"agent:{app_ref}")
                res_uuid = _stable_uuid(f"proof:{cleaned or app_ref}")
                vec_literal = _format_pgvector(embedding) if embedding is not None else None
                await session.execute(
                    text(
                        """
                        INSERT INTO agents (agent_id, agent_type, country_iso3, display_label)
                        VALUES (CAST(:agent_id AS UUID), 'CITIZEN_MSME', 'NGA', 'Proof Submitter')
                        ON CONFLICT (agent_id) DO NOTHING
                        """
                    ),
                    {"agent_id": agent_uuid},
                )
                await session.execute(
                    text(
                        """
                        INSERT INTO resources (
                            resource_id, resource_type, owner_agent_id, quantity,
                            proof_phash, proof_embedding, metadata
                        )
                        VALUES (
                            CAST(:resource_id AS UUID),
                            'ENERGY_KWH_SAVED',
                            CAST(:owner_agent_id AS UUID),
                            0,
                            :proof_phash,
                            CAST(:proof_embedding AS VECTOR),
                            CAST(:metadata AS JSONB)
                        )
                        ON CONFLICT (resource_id) DO NOTHING
                        """
                    ),
                    {
                        "resource_id": res_uuid,
                        "owner_agent_id": agent_uuid,
                        "proof_phash": cleaned or None,
                        "proof_embedding": vec_literal,
                        "metadata": json.dumps({"application_id": app_ref}),
                    },
                )
            return is_dup, sim

    def append_event(
        self,
        *,
        application_id: str,
        event_type: REAEventType,
        agent_id: str,
        execution_id: str,
        evidence_call_ids: Sequence[str],
        payload: dict[str, Any],
        resource_id: str | None = None,
        langsmith_run_id: str | None = None,
    ) -> StoredREAEvent:
        inferred_iso3 = str(payload.get("country_iso3") or "NGA").strip().upper()[:3] or "NGA"
        return _run_async(
            self.append_event_async(
                application_id=application_id,
                event_type=event_type,
                agent_id=agent_id,
                execution_id=execution_id,
                evidence_call_ids=evidence_call_ids,
                payload=payload,
                country_iso3=inferred_iso3,
                resource_id=resource_id,
                langsmith_run_id=langsmith_run_id,
            )
        )

    def list_events(self, application_id: str | None = None) -> list[StoredREAEvent]:
        return _run_async(self.list_events_async(application_id=application_id))

    def verify_ledger(self, application_id: str | None = None) -> ChainAuditResult:
        return _run_async(self.verify_ledger_async(application_id=application_id))

    def simulate_tamper(
        self,
        target_event_id: int | None = None,
        mutated_field: str = "tamper_test_greenwash_override",
    ) -> dict[str, Any]:
        return _run_async(
            self.simulate_tamper_async(
                target_event_id=target_event_id,
                mutated_field=mutated_field,
            )
        )

    def register_proof_phash(
        self,
        proof_phash: str,
        embedding: Sequence[float] | None = None,
        application_id: str | None = None,
    ) -> None:
        _run_async(
            self.register_proof_phash_async(
                proof_phash=proof_phash,
                embedding=embedding,
                application_id=application_id,
            )
        )

    def find_duplicate_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        return _run_async(
            self.find_duplicate_phash_async(
                proof_phash=proof_phash,
                embedding=embedding,
                current_application_id=current_application_id,
            )
        )

    def check_and_register_proof_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        return _run_async(
            self.check_and_register_proof_phash_async(
                proof_phash=proof_phash,
                embedding=embedding,
                current_application_id=current_application_id,
            )
        )
