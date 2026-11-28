"""Canonical Resources-Events-Agents (REA) domain entities."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

AgentType = Literal["CITIZEN_MSME", "LENDER_BANK", "CORPORATE_BUYER", "REGULATOR_DFI"]
ResourceType = Literal[
    "GREEN_CAPITAL_USD",
    "ENERGY_KWH_SAVED",
    "CO2E_TONNES_AVOIDED",
    "CIRCULAR_MATERIAL_KG",
]
REAEventType = Literal[
    "INGESTED",
    "ML_SCORED",
    "ONTOLOGY_QUERIED",
    "SKEPTIC_VERIFIED",
    "SKEPTIC_REFUTED",
    "Z3_PROVED",
    "DISBURSED",
]


@dataclass(frozen=True)
class Agent:
    """Economic participant in the VeriGreen REA accounting ledger."""

    agent_id: str
    agent_type: AgentType
    country_iso3: str
    display_label: str
    industry_isic: str | None = None


@dataclass(frozen=True)
class Resource:
    """Tracked financial or environmental resource stock/flow."""

    resource_id: str
    resource_type: ResourceType
    owner_agent_id: str
    quantity: float
    proof_phash: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.quantity < 0:
            raise ValueError("Resource quantity must be non-negative.")


@dataclass(frozen=True)
class REAEvent:
    """Append-only REA event anchored by an off-context execution handle and hash chain."""

    application_id: str
    event_type: REAEventType
    agent_id: str
    execution_id: str
    evidence_call_ids: tuple[str, ...]
    payload: dict[str, Any]
    prev_hash: str
    record_hash: str
    created_at_iso: str
    resource_id: str | None = None
    langsmith_run_id: str | None = None
