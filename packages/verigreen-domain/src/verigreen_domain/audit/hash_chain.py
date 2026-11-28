"""Canonical SHA-256 hash chain computation and verification (ADR-004)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

GENESIS_HASH = "0" * 64


def canonical_json(payload: dict[str, Any]) -> str:
    """Serialize a payload deterministically with sorted keys and compact separators."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_record_hash(
    prev_hash: str,
    payload: dict[str, Any],
    execution_id: str,
    created_at_iso: str,
) -> str:
    """Compute SHA-256 digest linking prev_hash, canonical payload, execution_id, and timestamp."""
    material = f"{prev_hash}|{canonical_json(payload)}|{execution_id}|{created_at_iso}".encode()
    return hashlib.sha256(material).hexdigest()


@dataclass(frozen=True)
class ChainEntry:
    """Single immutable audit ledger record."""

    event_id: int
    prev_hash: str
    payload: dict[str, Any]
    execution_id: str
    created_at_iso: str
    record_hash: str


@dataclass(frozen=True)
class ChainAuditResult:
    """Cryptographic verification outcome across an ordered REA event chain."""

    valid: bool
    checked_count: int
    corrupted_event_id: int | None = None
    reason: str = "verified"


def verify_chain(entries: Sequence[ChainEntry]) -> ChainAuditResult:
    """Verify hash chaining and payload integrity across every entry in order."""
    expected_prev = GENESIS_HASH
    for entry in entries:
        if entry.prev_hash != expected_prev:
            return ChainAuditResult(
                valid=False,
                checked_count=len(entries),
                corrupted_event_id=entry.event_id,
                reason=f"prev_hash mismatch at event_id={entry.event_id}",
            )
        recomputed = compute_record_hash(
            prev_hash=entry.prev_hash,
            payload=entry.payload,
            execution_id=entry.execution_id,
            created_at_iso=entry.created_at_iso,
        )
        if entry.record_hash != recomputed:
            return ChainAuditResult(
                valid=False,
                checked_count=len(entries),
                corrupted_event_id=entry.event_id,
                reason=f"record_hash mismatch at event_id={entry.event_id}",
            )
        expected_prev = entry.record_hash
    return ChainAuditResult(valid=True, checked_count=len(entries))
