"""LangGraph TypedDict state schema for VeriGreen 5-phase underwriting."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict


class UnderwritingState(TypedDict, total=False):
    """State persisted across LangGraph checkpoints for each underwriting application."""

    application_id: str
    agent_id: str
    country_iso3: str
    industry_isic: str
    loan_tier: Literal["micro", "sme", "corporate"]
    submitted_artifacts: list[str]
    missing_artifacts: list[str]
    investigator_model: str
    skeptic_model: str
    document_bytes_b64: str | None
    document_phash: str | None
    ocr_text: str
    raw_application: dict[str, Any]
    extracted_proof: dict[str, Any] | None
    ml_scoring: dict[str, Any] | None
    ontology_context: dict[str, Any] | None
    analysis_memo: str | None
    skeptic_verdict: Literal["PENDING", "SURVIVED", "REFUTED", "INCOMPLETE"]
    skeptic_rule_hits: list[str]
    skeptic_findings: list[str]
    z3_result: dict[str, Any] | None
    evidence_call_ids: Annotated[list[str], operator.add]
    final_decision: Literal[
        "PENDING", "AWAITING_CONSENT", "APPROVED", "REJECTED", "MISSING_EVIDENCE"
    ]
    selected_switch_ids: list[str]
    parent_verified_application_id: str | None
    human_consented: bool
    record_hash: str | None
    cost_summary: dict[str, Any] | None
    phase_trace: Annotated[list[dict[str, Any]], operator.add]
