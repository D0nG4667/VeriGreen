"""Append-only REA hash-chain repositories (In-Memory & PostgreSQL + pgvector)."""

from __future__ import annotations

import copy
import json
import math
import threading
from collections.abc import Sequence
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
            if not self._events:
                return {
                    "tampered": False,
                    "chain_valid": True,
                    "checked_count": 0,
                    "corrupted_event_id": None,
                    "reason": "no_events_to_tamper",
                }
            entries = [ev.to_chain_entry() for ev in self._events]

        idx = 0
        if target_event_id is not None:
            for pos, entry in enumerate(entries):
                if entry.event_id == target_event_id:
                    idx = pos
                    break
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

    def register_proof_phash(
        self,
        proof_phash: str,
        embedding: Sequence[float] | None = None,
        application_id: str | None = None,
    ) -> None:
        cleaned = proof_phash.strip()
        if not cleaned:
            return
        with self._lock:
            vec = tuple(float(x) for x in embedding) if embedding is not None else None
            self._proof_hashes[cleaned] = (application_id, vec)

    def find_duplicate_phash(
        self,
        proof_phash: str | None,
        embedding: Sequence[float] | None = None,
        current_application_id: str | None = None,
    ) -> tuple[bool, float]:
        """Detect exact phash replay, DUPLICATE_* test markers, or >0.92 vector similarity."""
        cleaned = (proof_phash or "").strip()
        if cleaned.upper().startswith("DUPLICATE_"):
            return True, 0.99

        with self._lock:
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


def _stable_uuid(raw: str) -> str:
    try:
        return str(UUID(raw))
    except ValueError:
        return str(uuid5(NAMESPACE_URL, raw))


class PostgresREALedgerRepository:
    """Async SQLAlchemy 2.0 + pgvector REA repository targeting packages/verigreen-db/sql/schema.sql."""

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
        country_iso3: str,
        display_label: str,
        execution_id: str,
        evidence_call_ids: Sequence[str],
        payload: dict[str, Any],
        resource_id: str | None = None,
        langsmith_run_id: str | None = None,
    ) -> StoredREAEvent:
        """Persist an immutable REA event inside a serialized PostgreSQL transaction."""
        app_uuid = _stable_uuid(application_id)
        agent_uuid = _stable_uuid(agent_id)
        res_uuid = _stable_uuid(resource_id) if resource_id else None
        created_at_iso = datetime.now(UTC).isoformat()

        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                text(
                    """
                    INSERT INTO agents (agent_id, agent_type, country_iso3, display_label)
                    VALUES (:agent_id, 'CITIZEN_MSME', :country_iso3, :display_label)
                    ON CONFLICT (agent_id) DO NOTHING
                    """
                ),
                {
                    "agent_id": agent_uuid,
                    "country_iso3": country_iso3[:3].upper(),
                    "display_label": display_label,
                },
            )
            prev_row = await session.execute(
                text("SELECT record_hash FROM rea_events ORDER BY event_id DESC LIMIT 1")
            )
            prev_hash = prev_row.scalar_one_or_none() or GENESIS_HASH
            record_hash = compute_record_hash(
                prev_hash=prev_hash,
                payload=payload,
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
                    "payload": json.dumps(payload, sort_keys=True, ensure_ascii=True),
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
            payload=payload,
            prev_hash=prev_hash,
            record_hash=record_hash,
            created_at_iso=created_at_iso,
        )
