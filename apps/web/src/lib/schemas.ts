import { z } from "zod";
import type { components } from "./api-types.generated";

export type OpenApiUnderwriteRequest = Partial<components["schemas"]["UnderwriteRequest"]> &
  Pick<
    components["schemas"]["UnderwriteRequest"],
    "requested_loan_usd" | "monthly_verified_revenue_usd"
  >;
export type OpenApiSimulateRequest = Partial<components["schemas"]["SimulateRequest"]>;
export type OpenApiSimulateSwitchesRequest = components["schemas"]["SimulateSwitchesRequest"];

export const HeadlineKpisSchema = z.object({
  verified_sovereigns_count: z.number(),
  quarantined_sovereigns_count: z.number(),
  underserved_green_alpha_global_count: z.number().optional(),
  underserved_green_alpha_africa_count: z.number(),
  africa_verified_count: z.number().optional(),
  mean_africa_ember_gco2_per_kwh: z.number(),
  mean_africa_findex_account_pct: z.number().optional(),
});

export const SovereignPointSchema = z.object({
  iso3: z.string(),
  country_name: z.string(),
  latest_year: z.number().optional(),
  is_africa: z.boolean(),
  axis1_financial_access_score: z.number().nullable(),
  axis2_resource_efficiency_score: z.number().nullable(),
  has_complete_dual_axis_evidence: z.boolean(),
  quadrant_id: z.string(),
  verigreen_quadrant: z.string(),
  mece_bucket_id: z.string().optional(),
  findex_account_pct: z.number().nullable().optional(),
  ext_ember_gco2_per_kwh: z.number().nullable().optional(),
  ext_unep_dmc_per_gdp: z.number().nullable().optional(),
});

export type SovereignPoint = z.infer<typeof SovereignPointSchema>;

export const ShapDriverSchema = z.object({
  axis: z.string().optional(),
  driver_method: z.string().optional(),
  shap_unit: z.string().optional(),
  feature: z.string(),
  display_name: z.string().optional(),
  feature_value: z.number().nullable().optional(),
  shap_impact: z.number(),
  direction: z.string(),
});

export type ShapDriver = z.infer<typeof ShapDriverSchema>;

export const Z3ResultSchema = z.object({
  z3_status: z.enum(["SAT", "UNSAT", "SKIPPED"]),
  approved_eligible: z.boolean().optional(),
  green_rate_discount_bps: z.number().default(0),
  approved_rate_bps: z.number().optional(),
  violated_covenants: z.array(z.string()).default([]),
});

export type Z3Result = z.infer<typeof Z3ResultSchema>;

export const MlScoringSchema = z.object({
  execution_id: z.string().optional(),
  country_iso3: z.string().optional(),
  access_prob: z.number().default(0),
  green_score: z.number().default(0),
  driver_method: z.string().optional(),
  model_version: z.string().optional(),
  scoring_mode: z.string().optional(),
  calibration_method: z.string().optional(),
  axis2_scoring_path: z.string().optional(),
  axis2_anchor_score: z.number().nullable().optional(),
  axis2_residual_delta: z.number().nullable().optional(),
  top_5_shap_drivers: z.array(ShapDriverSchema).default([]),
});

export type MlScoring = z.infer<typeof MlScoringSchema>;

export const PhaseTraceStepSchema = z.object({
  phase: z.string(),
  status: z.string(),
  summary: z.string().optional(),
  detail: z.string().optional(),
});

export type PhaseTraceStep = z.infer<typeof PhaseTraceStepSchema>;

export const OfferTermsSchema = z.object({
  principal_usd: z.number(),
  term_months: z.number(),
  base_rate_bps: z.number(),
  green_rate_discount_bps: z.number(),
  approved_rate_bps: z.number(),
  base_monthly_payment_usd: z.number(),
  monthly_payment_usd: z.number(),
  base_total_interest_usd: z.number(),
  total_interest_usd: z.number(),
  interest_saved_usd: z.number(),
});

export type OfferTerms = z.infer<typeof OfferTermsSchema>;

export const GreenSwitchSpecSchema = z.object({
  switch_id: z.string(),
  industry_isic: z.string(),
  title: z.string(),
  subtitle: z.string(),
  solar_share_delta_pct: z.number(),
  energy_spend_delta_pct: z.number(),
  diesel_delta_pct: z.number(),
  green_score_delta: z.number(),
});

export type GreenSwitchSpec = z.infer<typeof GreenSwitchSpecSchema>;

export const Sdg12ImpactSchema = z.object({
  country_iso3: z.string(),
  method_id: z.string(),
  is_estimate: z.boolean(),
  annual_grid_kwh: z.number(),
  kwh_displaced_annual: z.number(),
  tco2e_avoided_annual: z.number(),
  grid_factor_gco2_per_kwh: z.number().nullable(),
  grid_factor_source_id: z.enum(["ember_country", "unavailable"]),
  method_note: z.string(),
});

export type Sdg12Impact = z.infer<typeof Sdg12ImpactSchema>;

export const SimulateSwitchesResponseSchema = z.object({
  country_iso3: z.string(),
  industry_isic: z.string(),
  available_switches: z.array(GreenSwitchSpecSchema),
  selected_switch_ids: z.array(z.string()),
  adjusted_solar_share_pct: z.number(),
  adjusted_energy_spend_usd: z.number(),
  adjusted_diesel_receipts_usd: z.number(),
  ml_scoring: MlScoringSchema,
  z3_result: Z3ResultSchema,
  offer_terms: OfferTermsSchema.nullable().optional(),
  sdg12_impact: Sdg12ImpactSchema,
  remediation_guidance: z.array(z.string()).default([]),
  latency_ms: z.number(),
});

export type SimulateSwitchesResponse = z.infer<typeof SimulateSwitchesResponseSchema>;

export const BillExtractResponseSchema = z.object({
  proof_phash: z.string(),
  sha256_hex: z.string(),
  filename: z.string(),
  mime_type: z.string(),
  size_bytes: z.number(),
  extracted_text: z.string(),
  energy_spend_usd: z.number().nullable().optional(),
  kwh: z.number().nullable().optional(),
  unit_tariff_usd: z.number().nullable().optional(),
  claimed_solar_share_pct: z.number().nullable().optional(),
  has_editing_software_exif: z.boolean().default(false),
  prompt_injection_hits: z.array(z.string()).default([]),
  extraction_mode: z.enum(["vision_llm", "deterministic_parser"]),
  ephemeral_photo_deleted: z.boolean().default(true),
});

export type BillExtractResponse = z.infer<typeof BillExtractResponseSchema>;

export const ReaChainEventSchema = z.object({
  event_id: z.number(),
  application_id: z.string().optional(),
  event_type: z.string(),
  execution_id: z.string(),
  prev_hash: z.string(),
  record_hash: z.string(),
  created_at_iso: z.string(),
  payload: z.record(z.string(), z.unknown()),
});

export type ReaChainEvent = z.infer<typeof ReaChainEventSchema>;

export const UnderwriteResponseSchema = z.object({
  application_id: z.string(),
  country_iso3: z.string(),
  final_decision: z.enum([
    "PENDING",
    "AWAITING_CONSENT",
    "APPROVED",
    "REJECTED",
    "MISSING_EVIDENCE",
  ]),
  skeptic_verdict: z.enum(["PENDING", "SURVIVED", "REFUTED", "INCOMPLETE"]),
  skeptic_rule_hits: z.array(z.string()),
  skeptic_findings: z.array(z.string()),
  missing_artifacts: z.array(z.string()),
  z3_result: Z3ResultSchema,
  ml_scoring: MlScoringSchema,
  ontology_context: z.record(z.string(), z.unknown()),
  analysis_memo: z.string(),
  evidence_call_ids: z.array(z.string()),
  record_hash: z.string().nullable().optional(),
  interrupt_payload: z.array(z.record(z.string(), z.unknown())),
  phase_trace: z.array(PhaseTraceStepSchema),
  offer_terms: OfferTermsSchema.nullable().optional(),
  sdg12_impact: Sdg12ImpactSchema.nullable().optional(),
});

export type UnderwriteResponse = z.infer<typeof UnderwriteResponseSchema>;

export const StreamPhaseFrameSchema = z.object({
  event: z.literal("phase_update"),
  node: z.string(),
  application_id: z.string().nullable().optional(),
  data: z.object({ phase_trace: z.array(PhaseTraceStepSchema) }),
});

export const StreamCompleteFrameSchema = z.object({
  event: z.literal("workflow_complete"),
  application_id: z.string().nullable().optional(),
  data: UnderwriteResponseSchema,
});

export const ReplayScenarioSummarySchema = z.object({
  replay_id: z.string(),
  title: z.string(),
  country_iso3: z.string(),
  outcome_label: z.string(),
  final_decision: z.string(),
  z3_status: z.string(),
  skeptic_verdict: z.string(),
  green_rate_discount_bps: z.number(),
});

export type ReplayScenarioSummary = z.infer<typeof ReplayScenarioSummarySchema>;

export const ReplayTraceResponseSchema = ReplayScenarioSummarySchema.extend({
  summary_banner: z.string(),
  ml_scoring: MlScoringSchema,
  z3_result: Z3ResultSchema,
  skeptic_rule_hits: z.array(z.string()),
  skeptic_findings: z.array(z.string()),
  evidence_call_ids: z.array(z.string()),
  phase_trace: z.array(PhaseTraceStepSchema),
  rea_chain: z.array(ReaChainEventSchema),
  chain_verified: z.boolean(),
  sdg12_impact: z.record(z.string(), z.unknown()),
});

export type ReplayTraceResponse = z.infer<typeof ReplayTraceResponseSchema>;

export const MedianThresholdsSchema = z.object({
  axis1_access: z.number(),
  axis2_efficiency: z.number(),
});

export const QuadrantsResponseSchema = z.object({
  headline_kpis: HeadlineKpisSchema,
  quadrant_counts_global: z.record(z.string(), z.number()),
  quadrant_counts_africa: z.record(z.string(), z.number()),
  latest_median_thresholds: MedianThresholdsSchema.optional(),
  sovereigns: z.array(SovereignPointSchema),
});

export type QuadrantsResponse = z.infer<typeof QuadrantsResponseSchema>;

export const SimulateResponseSchema = z.object({
  region: z.string(),
  country_iso3: z.string().nullable(),
  eligible_markets_count: z.number(),
  underserved_alpha_markets_count: z.number(),
  msmes_banked_projected: z.number(),
  capital_deployed_usd: z.number(),
  capital_shifted_to_alpha_usd: z.number(),
  energy_mwh_displaced_annual: z.number(),
  co2e_tonnes_avoided_annual: z.number(),
  material_intensity_reduction_pct: z.number(),
  weighted_ember_gco2_per_kwh: z.number(),
  estimated_borrower_interest_saved_usd: z.number(),
});

export type SimulateResponse = z.infer<typeof SimulateResponseSchema>;

export const AuditVerifyResponseSchema = z.object({
  valid: z.boolean(),
  checked_count: z.number(),
  corrupted_event_id: z.number().nullable().optional(),
  reason: z.string(),
});

export type AuditVerifyResponse = z.infer<typeof AuditVerifyResponseSchema>;

export const SimulateTamperResponseSchema = z.object({
  tampered: z.boolean(),
  target_event_id: z.number().nullable().optional(),
  chain_valid: z.boolean(),
  checked_count: z.number(),
  corrupted_event_id: z.number().nullable().optional(),
  reason: z.string(),
  live_ledger_intact: z.boolean(),
});

export type SimulateTamperResponse = z.infer<typeof SimulateTamperResponseSchema>;

export const OntologyKPIItemSchema = z.object({
  kpi_id: z.string(),
  name: z.string(),
  term_id: z.string(),
  description: z.string(),
  tables: z.array(z.string()),
  grain_note: z.string(),
  sql: z.string(),
});

export const OntologyKPIsResponseSchema = z.object({
  database_role: z.string(),
  kpis: z.array(OntologyKPIItemSchema),
});

export type OntologyKPIItem = z.infer<typeof OntologyKPIItemSchema>;
export type OntologyKPIsResponse = z.infer<typeof OntologyKPIsResponseSchema>;

export const OntologyAskResponseSchema = z.object({
  question: z.string(),
  answerable: z.boolean(),
  status: z.enum(["ANSWERED", "UNANSWERABLE"]),
  answer_summary: z.string(),
  certified_kpi_id: z.string(),
  sql_query: z.string(),
  result_sha256: z.string(),
  evidence_call_id: z.string(),
  row_count: z.number(),
  truncated: z.boolean(),
  rows: z.array(z.record(z.string(), z.unknown())),
  source_mode: z.enum(["auto_ontology_mcp", "certified_sql_fallback"]),
});

export type OntologyAskResponse = z.infer<typeof OntologyAskResponseSchema>;

export const RuntimeStatusResponseSchema = z.object({
  status: z.literal("ok"),
  service: z.string(),
  version: z.string(),
  storage_mode: z.enum(["postgres", "in_memory"]),
  ml_mode: z.enum(["joblib_live", "country_prior_fallback"]),
  ontology_mode: z.enum(["auto_ontology_mcp", "postgres_ro", "sqlite_mirror"]),
  rea_event_count: z.number(),
  verified_sovereigns_count: z.number(),
});

export type RuntimeStatusResponse = z.infer<typeof RuntimeStatusResponseSchema>;

export const NeonHealthResponseSchema = z.object({
  status: z.string(),
  postgres: z.object({
    configured: z.boolean(),
    connected: z.boolean(),
    pgvectorEnabled: z.boolean(),
    sovereignCount: z.number().nullable(),
    error: z.string().nullable(),
  }),
  auth: z.object({
    configured: z.boolean(),
    reachable: z.boolean(),
  }),
});

export type NeonHealthResponse = z.infer<typeof NeonHealthResponseSchema>;
