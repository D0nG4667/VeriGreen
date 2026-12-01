"""Strict Pydantic v2 request/response DTO contracts for VeriGreen API v1."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


def _default_bill_end_iso() -> str:
    return (datetime.now(UTC).date() - timedelta(days=5)).isoformat()


def _default_issue_date_iso() -> str:
    return (datetime.now(UTC).date() - timedelta(days=2)).isoformat()


class UnderwriteRequest(BaseModel):
    """Applicant submission payload for 5-phase LangGraph green underwriting."""

    agent_id: str | None = Field(default=None, max_length=64)
    country_iso3: str = Field(default="NGA", min_length=3, max_length=3)
    industry_isic: str = Field(default="C10_AGRO_COLDCHAIN", min_length=2, max_length=64)
    loan_tier: Literal["micro", "sme", "corporate"] = "micro"
    requested_loan_usd: float = Field(gt=0.0, le=5_000_000.0)
    monthly_verified_revenue_usd: float = Field(gt=0.0, le=50_000_000.0)
    existing_monthly_debt_usd: float = Field(default=0.0, ge=0.0)
    energy_spend_usd: float = Field(default=120.0, ge=0.0)
    claimed_solar_share_pct: float = Field(default=0.0)
    diesel_receipts_usd: float = Field(default=0.0, ge=0.0)
    submitted_artifacts: list[str] = Field(default_factory=lambda: ["utility_bill", "cashflow_3m"])
    proof_phash: str | None = Field(default=None, max_length=128)
    proof_embedding: list[float] | None = None
    ocr_text: str = Field(default="", max_length=20_000)
    kwh: float | None = Field(default=None, ge=0.0)
    unit_tariff_usd: float | None = Field(default=None, gt=0.0)
    fixed_charges_usd: float = Field(default=0.0, ge=0.0)
    taxes_usd: float = Field(default=0.0, ge=0.0)
    declared_total_usd: float | None = Field(default=None, ge=0.0)
    has_storage_battery: bool = False
    has_editing_software_exif: bool = False
    bill_end_iso: str = Field(default_factory=_default_bill_end_iso)
    issue_date_iso: str = Field(default_factory=_default_issue_date_iso)
    selected_switch_ids: list[str] = Field(default_factory=list)


class ConsentRequest(BaseModel):
    """Explicit borrower consent resuming LangGraph interrupt()."""

    approved: bool
    selected_switch_ids: list[str] | None = None


class ReapplySwitchesRequest(BaseModel):
    """Re-verify a Skeptic-approved UNSAT application with selected Green Switches."""

    selected_switch_ids: list[str] = Field(min_length=1)


class GreenSwitchSpecDTO(BaseModel):
    """Single actionable efficiency upgrade available for a borrower sector."""

    switch_id: str
    industry_isic: str
    title: str
    subtitle: str
    solar_share_delta_pct: float
    energy_spend_delta_pct: float
    diesel_delta_pct: float
    green_score_delta: float


class SimulateSwitchesRequest(BaseModel):
    """Stateless borrower Green Switch simulation input (under 50 ms)."""

    country_iso3: str = Field(default="NGA", min_length=3, max_length=3)
    industry_isic: str = Field(default="C10_AGRO_COLDCHAIN", min_length=2, max_length=64)
    requested_loan_usd: float = Field(gt=0.0, le=5_000_000.0)
    monthly_verified_revenue_usd: float = Field(gt=0.0, le=50_000_000.0)
    existing_monthly_debt_usd: float = Field(default=0.0, ge=0.0)
    energy_spend_usd: float = Field(default=120.0, ge=0.0)
    claimed_solar_share_pct: float = Field(default=0.0)
    diesel_receipts_usd: float = Field(default=0.0, ge=0.0)
    kwh: float | None = Field(default=None, ge=0.0)
    unit_tariff_usd: float | None = Field(default=None, gt=0.0)
    skeptic_verdict: Literal["PENDING", "SURVIVED", "REFUTED", "INCOMPLETE"] = "SURVIVED"
    selected_switch_ids: list[str] = Field(default_factory=list)
    base_rate_bps: int = Field(default=1800, ge=300, le=5000)
    term_months: int = Field(default=12, ge=1, le=120)


class SimulateSwitchesResponse(BaseModel):
    """Updated Z3 eligibility, amortized offer, SDG 12 estimate, and remediation hints."""

    country_iso3: str
    industry_isic: str
    available_switches: list[GreenSwitchSpecDTO]
    selected_switch_ids: list[str]
    adjusted_solar_share_pct: float
    adjusted_energy_spend_usd: float
    adjusted_diesel_receipts_usd: float
    ml_scoring: dict[str, Any]
    z3_result: dict[str, Any]
    offer_terms: OfferTermsDTO | None = None
    sdg12_impact: Sdg12ImpactDTO
    remediation_guidance: list[str] = Field(default_factory=list)
    latency_ms: float


class BillExtractResponse(BaseModel):
    """Ephemeral bill inspection response returned without persisting raw upload bytes."""

    proof_phash: str
    sha256_hex: str
    filename: str
    mime_type: str
    size_bytes: int
    extracted_text: str
    energy_spend_usd: float | None = None
    kwh: float | None = None
    unit_tariff_usd: float | None = None
    claimed_solar_share_pct: float | None = None
    has_editing_software_exif: bool = False
    prompt_injection_hits: list[str] = Field(default_factory=list)
    extraction_mode: Literal["vision_llm", "deterministic_parser"]
    ephemeral_photo_deleted: bool = True


class OfferTermsDTO(BaseModel):
    """Amortized offer computed by verigreen-domain from a Z3-proven discount."""

    principal_usd: float
    term_months: int
    base_rate_bps: int
    green_rate_discount_bps: int
    approved_rate_bps: int
    base_monthly_payment_usd: float
    monthly_payment_usd: float
    base_total_interest_usd: float
    total_interest_usd: float
    interest_saved_usd: float


class Sdg12ImpactDTO(BaseModel):
    """Modelled SDG 12 estimate anchored on the borrower's verified country Ember factor."""

    country_iso3: str
    method_id: str
    is_estimate: bool = True
    annual_grid_kwh: float
    kwh_displaced_annual: float
    tco2e_avoided_annual: float
    grid_factor_gco2_per_kwh: float | None = None
    grid_factor_source_id: Literal["ember_country", "unavailable"]
    method_note: str


class UnderwriteResponse(BaseModel):
    """Unified underwriting response serialized for Next.js 16 and REST clients."""

    application_id: str
    country_iso3: str
    final_decision: Literal[
        "PENDING", "AWAITING_CONSENT", "APPROVED", "REJECTED", "MISSING_EVIDENCE"
    ]
    skeptic_verdict: Literal["PENDING", "SURVIVED", "REFUTED", "INCOMPLETE"]
    skeptic_rule_hits: list[str] = Field(default_factory=list)
    skeptic_findings: list[str] = Field(default_factory=list)
    missing_artifacts: list[str] = Field(default_factory=list)
    z3_result: dict[str, Any] = Field(default_factory=dict)
    ml_scoring: dict[str, Any] = Field(default_factory=dict)
    ontology_context: dict[str, Any] = Field(default_factory=dict)
    analysis_memo: str = ""
    evidence_call_ids: list[str] = Field(default_factory=list)
    record_hash: str | None = None
    interrupt_payload: list[dict[str, Any]] = Field(default_factory=list)
    phase_trace: list[dict[str, Any]] = Field(default_factory=list)
    offer_terms: OfferTermsDTO | None = None
    sdg12_impact: Sdg12ImpactDTO | None = None


class ReplayScenarioSummary(BaseModel):
    """Catalog summary for a Zero-Key Judge Replay trace."""

    replay_id: str
    title: str
    country_iso3: str
    outcome_label: str
    final_decision: str
    z3_status: str
    skeptic_verdict: str
    green_rate_discount_bps: int


class ReplayTraceResponse(ReplayScenarioSummary):
    """Complete signed trace payload for instant zero-key judge playback."""

    summary_banner: str
    ml_scoring: dict[str, Any]
    z3_result: dict[str, Any]
    skeptic_rule_hits: list[str]
    skeptic_findings: list[str]
    evidence_call_ids: list[str]
    phase_trace: list[dict[str, Any]]
    rea_chain: list[dict[str, Any]]
    chain_verified: bool
    sdg12_impact: dict[str, Any]


class QuadrantsResponse(BaseModel):
    """Global and Africa sovereign quadrant snapshot from Medallion Gold SSOT."""

    headline_kpis: dict[str, Any]
    quadrant_counts_global: dict[str, int]
    quadrant_counts_africa: dict[str, int]
    latest_median_thresholds: dict[str, float] = Field(
        default_factory=lambda: {"axis1_access": 53.53, "axis2_efficiency": 60.02}
    )
    sovereigns: list[dict[str, Any]]


class RuntimeStatusResponse(BaseModel):
    """Live runtime operational telemetry distinguishing storage, ML, and ontology modes."""

    status: Literal["ok"] = "ok"
    service: str = "verigreen-api"
    version: str
    storage_mode: Literal["postgres", "in_memory"]
    ml_mode: Literal["joblib_live", "country_prior_fallback"]
    ontology_mode: Literal["auto_ontology_mcp", "postgres_ro", "sqlite_mirror"]
    rea_event_count: int
    verified_sovereigns_count: int


class SimulateRequest(BaseModel):
    """Parameters for What-If Concessional Pool, Subsidy & Threshold Simulator."""

    region: Literal["Africa", "Global", "Country"] = "Africa"
    country_iso3: str | None = Field(default=None, min_length=3, max_length=3)
    concessional_pool_usd_millions: float = Field(default=25.0, gt=0.0, le=5000.0)
    green_rate_subsidy_bps: int = Field(default=250, ge=0, le=450)
    min_green_score_threshold: float = Field(default=55.0, ge=50.0, le=85.0)
    avg_msme_loan_usd: float = Field(default=2500.0, ge=250.0, le=100_000.0)

    @model_validator(mode="after")
    def _validate_country_scope(self) -> SimulateRequest:
        if self.region == "Country" and not self.country_iso3:
            raise ValueError("country_iso3 is required when region is 'Country'.")
        return self


class SimulateResponse(BaseModel):
    """Deterministic capital, CO2e, and UNEP SDG 12 material intensity projection."""

    region: str
    country_iso3: str | None
    eligible_markets_count: int
    underserved_alpha_markets_count: int
    msmes_banked_projected: int
    capital_deployed_usd: float
    capital_shifted_to_alpha_usd: float
    energy_mwh_displaced_annual: float
    co2e_tonnes_avoided_annual: float
    material_intensity_reduction_pct: float
    weighted_ember_gco2_per_kwh: float
    estimated_borrower_interest_saved_usd: float


class AuditVerifyRequest(BaseModel):
    """Optional application scope filter for REA ledger verification."""

    application_id: str | None = None


class AuditVerifyResponse(BaseModel):
    """Cryptographic hash-chain audit response."""

    valid: bool
    checked_count: int
    corrupted_event_id: int | None = None
    reason: str


class SimulateTamperRequest(BaseModel):
    """Target event selection for non-destructive tamper-detection demonstration."""

    target_event_id: int | None = None
    mutated_field: str = "tampered_discount_override"


class SimulateTamperResponse(BaseModel):
    """Result proving single-byte mutation breaks SHA-256 verification cleanly."""

    tampered: bool
    target_event_id: int | None = None
    chain_valid: bool
    checked_count: int
    corrupted_event_id: int | None = None
    reason: str
    live_ledger_intact: bool


class OntologyAskRequest(BaseModel):
    """Natural-language question targeting the certified VeriGreen semantic ledger."""

    question: str = Field(min_length=3, max_length=500)


class OntologyAskResponse(BaseModel):
    """Certified SQL answer, query text, and canonical SHA-256 result proof."""

    question: str
    answerable: bool = True
    status: Literal["ANSWERED", "UNANSWERABLE"] = "ANSWERED"
    answer_summary: str
    certified_kpi_id: str
    sql_query: str
    result_sha256: str
    evidence_call_id: str = ""
    row_count: int = 0
    truncated: bool = False
    rows: list[dict[str, Any]]
    source_mode: Literal["auto_ontology_mcp", "certified_sql_fallback"]


class OntologyKPIItem(BaseModel):
    """Metadata and certified ANSI SQL definition for one SqlAttribute KPI."""

    kpi_id: str
    name: str
    term_id: str
    description: str
    tables: list[str]
    grain_note: str
    sql: str


class OntologyKPIsResponse(BaseModel):
    """Catalog response listing all certified Auto Ontology KPIs."""

    database_role: str = "verigreen_ontology_ro"
    kpis: list[OntologyKPIItem]
