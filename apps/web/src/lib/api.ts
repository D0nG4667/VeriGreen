import { z } from "zod";
import {
  FALLBACK_ONTOLOGY_ANSWER,
  FALLBACK_ONTOLOGY_KPIS,
  FALLBACK_QUADRANTS,
  FALLBACK_REPLAY_SUMMARIES,
  FALLBACK_REPLAY_TRACES,
  FALLBACK_TAMPER,
} from "./fixtures";
import {
  type AuditVerifyResponse,
  AuditVerifyResponseSchema,
  type OntologyAskResponse,
  OntologyAskResponseSchema,
  type OntologyKPIItem,
  OntologyKPIsResponseSchema,
  type OpenApiSimulateRequest,
  type OpenApiUnderwriteRequest,
  type QuadrantsResponse,
  QuadrantsResponseSchema,
  type ReplayScenarioSummary,
  ReplayScenarioSummarySchema,
  type ReplayTraceResponse,
  ReplayTraceResponseSchema,
  type SimulateResponse,
  SimulateResponseSchema,
  type SimulateTamperResponse,
  SimulateTamperResponseSchema,
  type SovereignPoint,
  type UnderwriteResponse,
  UnderwriteResponseSchema,
} from "./schemas";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiHttpError extends Error {
  readonly status: number;

  constructor(status: number, path: string, detail?: string) {
    super(detail ? `HTTP ${status} on ${path}: ${detail}` : `HTTP ${status} on ${path}`);
    this.status = status;
  }
}

async function fetchValidated<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail: string | undefined;
    try {
      const errJson: unknown = await res.json();
      if (typeof errJson === "object" && errJson !== null && "detail" in errJson) {
        detail = String((errJson as { detail: unknown }).detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiHttpError(res.status, path, detail);
  }
  const raw: unknown = await res.json();
  return schema.parse(raw);
}

function evaluateOfflineUnderwrite(payload: OpenApiUnderwriteRequest): UnderwriteResponse {
  const country = payload.country_iso3 ?? "NGA";
  const loanUsd = payload.requested_loan_usd;
  const revenueUsd = payload.monthly_verified_revenue_usd;
  const existingDebt = payload.existing_monthly_debt_usd ?? 0;
  const energySpend = payload.energy_spend_usd ?? 0;
  const solarPct = payload.claimed_solar_share_pct ?? 50;
  const dieselUsd = payload.diesel_receipts_usd ?? 0;
  const submitted = payload.submitted_artifacts ?? [];
  const required = ["utility_bill", "cashflow_3m"];
  const missing = required.filter((req) => !submitted.includes(req));

  const sovMatch = FALLBACK_QUADRANTS.sovereigns.find((s) => s.iso3 === country);
  const baseGreen = sovMatch?.axis2_resource_efficiency_score ?? 65.0;
  const greenScore = Math.min(
    98,
    Math.max(25, Math.round((baseGreen * 0.5 + solarPct * 0.5) * 10) / 10),
  );

  const skepticHits: string[] = [];
  const skepticFindings: string[] = [];
  if (payload.proof_phash === "DUPLICATE_FORGED_DIESEL_01") {
    skepticHits.push("SK_REPLAY");
    skepticFindings.push("Proof matches prior submission (perceptual similarity 0.99).");
  }
  if (solarPct >= 80 && dieselUsd > 100) {
    skepticHits.push("SK_PHYSICAL");
    skepticFindings.push(
      "Claimed clean solar share >= 80% contradicts heavy backup diesel expenditure.",
    );
  }

  if (missing.length > 0) {
    return {
      application_id: `offline_missing_${Date.now()}`,
      country_iso3: country,
      final_decision: "MISSING_EVIDENCE",
      skeptic_verdict: "INCOMPLETE",
      skeptic_rule_hits: [],
      skeptic_findings: [],
      missing_artifacts: missing,
      z3_result: {
        z3_status: "SKIPPED",
        approved_eligible: false,
        green_rate_discount_bps: 0,
        violated_covenants: [],
      },
      ml_scoring: {
        execution_id: "offline_skipped",
        country_iso3: country,
        access_prob: 0,
        green_score: greenScore,
        scoring_mode: "offline_deterministic_domain",
        top_5_shap_drivers: [],
      },
      ontology_context: { source_mode: "certified_sql_fallback", country_iso3: country },
      analysis_memo: `Missing required evidence artifacts before Z3 pricing: ${missing.join(", ")}.`,
      evidence_call_ids: ["coverage_gap_missing_evidence"],
      record_hash: null,
      interrupt_payload: [],
      phase_trace: [
        { phase: "PLAN", status: "ok" },
        { phase: "EXECUTE", status: "ok" },
        { phase: "COVERAGE_GAP", status: "MISSING_EVIDENCE" },
      ],
    };
  }

  const violated: string[] = [];
  if (skepticHits.length > 0) violated.push("RULE_SKEPTIC_PROOF_SURVIVED");
  const dsrRatio = revenueUsd > 0 ? (existingDebt + loanUsd / 12) / revenueUsd : 1.0;
  if (revenueUsd <= 0 || loanUsd <= 0 || dsrRatio > 0.4) violated.push("RULE_MAX_DSR_40_PCT");
  if (greenScore < 55) violated.push("RULE_SDG12_MIN_GREEN_SCORE_55");
  const energyRatio = revenueUsd > 0 ? energySpend / revenueUsd : 1.0;
  if (energyRatio > 0.25) violated.push("RULE_MAX_ENERGY_INTENSITY_25_PCT");
  if (loanUsd > 3.0 * revenueUsd) violated.push("RULE_MAX_LOAN_3X_MONTHLY_REV");

  const baseRate = 1800;
  const floorRate = 1300;
  const rawDiscount = Math.max(0, Math.floor((greenScore - 55.0) * 10));
  const candidateDiscount = Math.min(450, rawDiscount, Math.max(0, baseRate - floorRate));
  const approved = violated.length === 0;
  const appliedDiscount = approved ? candidateDiscount : 0;
  const approvedRate = baseRate - appliedDiscount;

  return {
    application_id: `offline_${country.toLowerCase()}_${Date.now()}`,
    country_iso3: country,
    final_decision: approved ? "AWAITING_CONSENT" : "REJECTED",
    skeptic_verdict: skepticHits.length > 0 ? "REFUTED" : "SURVIVED",
    skeptic_rule_hits: skepticHits,
    skeptic_findings: skepticFindings,
    missing_artifacts: [],
    z3_result: {
      z3_status: approved ? "SAT" : "UNSAT",
      approved_eligible: approved,
      green_rate_discount_bps: appliedDiscount,
      approved_rate_bps: approvedRate,
      violated_covenants: violated,
    },
    ml_scoring: {
      execution_id: `offline_ml_${country.toLowerCase()}`,
      country_iso3: country,
      access_prob: Number(
        (((sovMatch?.axis1_financial_access_score ?? 45) / 100) * 0.9 + 0.1).toFixed(4),
      ),
      green_score: greenScore,
      scoring_mode: "offline_deterministic_domain",
      top_5_shap_drivers: [
        {
          feature: "claimed_solar_share_pct",
          display_name: `Solar Energy Share (${solarPct}%)`,
          shap_impact: Number(((solarPct - 50) / 100).toFixed(4)),
          direction: solarPct >= 50 ? "positive" : "negative",
        },
        {
          feature: "energy_intensity_ratio",
          display_name: `Energy Intensity Ratio (${(energyRatio * 100).toFixed(1)}%)`,
          shap_impact: Number((0.15 - energyRatio).toFixed(4)),
          direction: energyRatio <= 0.15 ? "positive" : "negative",
        },
      ],
    },
    ontology_context: { source_mode: "certified_sql_fallback", country_iso3: country },
    analysis_memo: approved
      ? `Offline Z3 SAT | Green Score ${greenScore.toFixed(1)}/100 qualifies for -${appliedDiscount} bps green APR discount.`
      : `Blocked (${violated.join(", ")}) by offline Z3/Skeptic policy parity.`,
    evidence_call_ids: [`offline_ml_${country.toLowerCase()}`, "offline_skeptic", "offline_z3"],
    record_hash: "8f4a2b1c9d0e7f3a1234567890abcdef8f4a2b1c9d0e7f3a1234567890abcdef",
    interrupt_payload: approved
      ? [
          {
            question: "Confirm and sign this green working-capital offer?",
            approved_rate_bps: approvedRate,
            green_rate_discount_bps: appliedDiscount,
          },
        ]
      : [],
    phase_trace: [
      { phase: "PLAN", status: "ok" },
      { phase: "EXECUTE", status: "ok" },
      { phase: "ANALYZE", status: "ok" },
      { phase: "SKEPTIC_CHALLENGE", status: skepticHits.length > 0 ? "REFUTED" : "SURVIVED" },
      { phase: "FINALIZE_GATE", status: approved ? "AWAITING_CONSENT" : "REJECTED" },
    ],
  };
}

function evaluateOfflineSimulation(req: OpenApiSimulateRequest): SimulateResponse {
  const region = req.region ?? "Africa";
  const countryIso = req.country_iso3 ? req.country_iso3.trim().toUpperCase() : null;
  const poolMillions = req.concessional_pool_usd_millions ?? 25;
  const subsidyBps = req.green_rate_subsidy_bps ?? 250;
  const minGreen = req.min_green_score_threshold ?? 55;
  const avgLoan = req.avg_msme_loan_usd ?? 2500;

  const verified = FALLBACK_QUADRANTS.sovereigns.filter((r) => r.has_complete_dual_axis_evidence);
  let scoped: SovereignPoint[];
  if (region === "Africa") {
    scoped = verified.filter((r) => r.is_africa);
  } else if (region === "Country" && countryIso) {
    const matched = verified.filter((r) => r.iso3.toUpperCase() === countryIso);
    scoped = matched.length > 0 ? matched : verified;
  } else {
    scoped = verified;
  }

  const eligible = scoped.filter((r) => r.axis2_resource_efficiency_score >= minGreen);
  const alpha = eligible.filter((r) => r.quadrant_id === "underserved_green_alpha");

  const poolUsd = poolMillions * 1_000_000;
  const msmesBanked = Math.floor(poolUsd / avgLoan);
  const alphaRatio = eligible.length > 0 ? alpha.length / eligible.length : 0.35;
  const capitalShifted = Math.round(poolUsd * alphaRatio * 100) / 100;

  const sourcePool = eligible.length > 0 ? eligible : scoped;
  const emberVals = sourcePool
    .map((r) => r.ext_ember_gco2_per_kwh)
    .filter((v): v is number => v != null);
  const weightedEmber =
    emberVals.length > 0 ? emberVals.reduce((a, b) => a + b, 0) / emberVals.length : 391.01;

  const subsidyMult = 1.0 + (subsidyBps / 450.0) * 0.35;
  const mwhDisplaced = (msmesBanked * 3600.0 * subsidyMult) / 1000.0;
  const co2eTonnes = (mwhDisplaced * weightedEmber) / 1000.0;

  const dmcVals = sourcePool
    .map((r) => r.ext_unep_dmc_per_gdp)
    .filter((v): v is number => v != null);
  const meanDmc = dmcVals.length > 0 ? dmcVals.reduce((a, b) => a + b, 0) / dmcVals.length : 1.5;
  const materialReductionPct = Math.min(
    28.0,
    (subsidyBps / 450.0) * 14.0 + 2.5 / Math.max(meanDmc, 0.5),
  );
  const interestSaved = poolUsd * (subsidyBps / 10_000.0);

  return {
    region,
    country_iso3: region === "Country" ? countryIso : null,
    eligible_markets_count: eligible.length,
    underserved_alpha_markets_count: alpha.length,
    msmes_banked_projected: msmesBanked,
    capital_deployed_usd: Math.round(poolUsd * 100) / 100,
    capital_shifted_to_alpha_usd: capitalShifted,
    energy_mwh_displaced_annual: Math.round(mwhDisplaced * 100) / 100,
    co2e_tonnes_avoided_annual: Math.round(co2eTonnes * 100) / 100,
    material_intensity_reduction_pct: Math.round(materialReductionPct * 100) / 100,
    weighted_ember_gco2_per_kwh: Math.round(weightedEmber * 100) / 100,
    estimated_borrower_interest_saved_usd: Math.round(interestSaved * 100) / 100,
  };
}

export async function getQuadrants(): Promise<{ data: QuadrantsResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/quadrants", QuadrantsResponseSchema);
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: FALLBACK_QUADRANTS, offline: true };
  }
}

export async function getReplayCatalog(): Promise<{
  data: ReplayScenarioSummary[];
  offline: boolean;
}> {
  try {
    const data = await fetchValidated("/api/v1/replay", z.array(ReplayScenarioSummarySchema));
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: FALLBACK_REPLAY_SUMMARIES, offline: true };
  }
}

export async function getReplayTrace(
  replayId: string,
): Promise<{ data: ReplayTraceResponse; offline: boolean }> {
  try {
    const data = await fetchValidated(`/api/v1/replay/${replayId}`, ReplayTraceResponseSchema);
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    const fallback =
      FALLBACK_REPLAY_TRACES[replayId] ?? FALLBACK_REPLAY_TRACES["lagos-coldchain-approved"];
    if (!fallback) {
      throw new Error(`Missing fallback replay trace for ${replayId}`);
    }
    return { data: fallback, offline: true };
  }
}

export async function submitUnderwriting(
  payload: OpenApiUnderwriteRequest,
): Promise<{ data: UnderwriteResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/underwrite", UnderwriteResponseSchema, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: evaluateOfflineUnderwrite(payload), offline: true };
  }
}

export async function submitConsentDecision(
  applicationId: string,
  approved: boolean,
  priorOutcome?: UnderwriteResponse | null,
): Promise<{ data: UnderwriteResponse; offline: boolean }> {
  try {
    const data = await fetchValidated(
      `/api/v1/underwrite/${applicationId}/consent`,
      UnderwriteResponseSchema,
      {
        method: "POST",
        body: JSON.stringify({ approved }),
      },
    );
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    const base = FALLBACK_REPLAY_TRACES["lagos-coldchain-approved"];
    const z3Res = priorOutcome?.z3_result ??
      base?.z3_result ?? {
        z3_status: "SAT",
        approved_eligible: true,
        green_rate_discount_bps: 280,
        violated_covenants: [],
      };
    const mlRes = priorOutcome?.ml_scoring ??
      base?.ml_scoring ?? {
        access_prob: 0.7886,
        green_score: 83.0,
        top_5_shap_drivers: [],
      };
    return {
      data: {
        application_id: applicationId,
        country_iso3: priorOutcome?.country_iso3 ?? base?.country_iso3 ?? "NGA",
        final_decision: approved ? "APPROVED" : "REJECTED",
        skeptic_verdict: "SURVIVED",
        skeptic_rule_hits: [],
        skeptic_findings: [],
        missing_artifacts: [],
        z3_result: z3Res,
        ml_scoring: mlRes,
        ontology_context: { source_mode: "certified_sql_fallback" },
        analysis_memo: approved
          ? "Offline borrower consent signed; simulated REA DISBURSED hash-chain link appended."
          : "Borrower declined credit offer.",
        evidence_call_ids: [...(priorOutcome?.evidence_call_ids ?? []), "rea_disb_offline_signed"],
        record_hash: "91d0f3a4b5c6e7f81234567890abcdef91d0f3a4b5c6e7f81234567890abcdef",
        interrupt_payload: [],
        phase_trace: [
          ...(priorOutcome?.phase_trace ?? []),
          { phase: "DISBURSED", status: approved ? "APPROVED" : "REJECTED" },
        ],
      },
      offline: true,
    };
  }
}

export async function runPolicySimulation(
  req: OpenApiSimulateRequest,
): Promise<{ data: SimulateResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/simulate", SimulateResponseSchema, {
      method: "POST",
      body: JSON.stringify(req),
    });
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: evaluateOfflineSimulation(req), offline: true };
  }
}

export async function verifyAuditChain(
  applicationId?: string,
): Promise<{ data: AuditVerifyResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/audit/verify-chain", AuditVerifyResponseSchema, {
      method: "POST",
      body: JSON.stringify(applicationId ? { application_id: applicationId } : {}),
    });
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return {
      data: {
        valid: true,
        checked_count: 5,
        corrupted_event_id: null,
        reason: "Offline replay verification: signed 5-event REA chain intact.",
      },
      offline: true,
    };
  }
}

export async function simulateAuditTamper(
  targetEventId = 2,
): Promise<{ data: SimulateTamperResponse; offline: boolean }> {
  try {
    const data = await fetchValidated(
      "/api/v1/audit/simulate-tamper",
      SimulateTamperResponseSchema,
      {
        method: "POST",
        body: JSON.stringify({ target_event_id: targetEventId }),
      },
    );
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: FALLBACK_TAMPER, offline: true };
  }
}

export async function listOntologyKPIs(): Promise<{
  data: OntologyKPIItem[];
  offline: boolean;
}> {
  try {
    const res = await fetchValidated("/api/v1/ontology/kpis", OntologyKPIsResponseSchema);
    return { data: res.kpis, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: FALLBACK_ONTOLOGY_KPIS, offline: true };
  }
}

export async function askCertifiedOntologyStream(
  question: string,
  onStage?: (stage: string) => void,
): Promise<{ data: OntologyAskResponse; offline: boolean }> {
  try {
    const res = await fetch(`${API_BASE}/api/v1/ontology/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!res.ok || !res.body) {
      throw new ApiHttpError(res.status, "/api/v1/ontology/ask/stream");
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "message";
    let finalResult: OntologyAskResponse | null = null;

    const processLines = (lines: string[]) => {
      for (const rawLine of lines) {
        const line = rawLine.trim();
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
          onStage?.(currentEvent);
        } else if (line.startsWith("data:") && currentEvent === "result") {
          const parsed: unknown = JSON.parse(line.slice(5).trim());
          finalResult = OntologyAskResponseSchema.parse(parsed);
        }
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      processLines(lines);
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      processLines(buffer.split("\n"));
    }
    if (finalResult) {
      return { data: finalResult, offline: false };
    }
    throw new Error("SSE stream ended without result frame");
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    const low = question.toLowerCase();
    if (low.includes("smart") || low.includes("meter") || low.includes("delete")) {
      return {
        data: {
          question,
          answerable: false,
          status: "UNANSWERABLE",
          answer_summary:
            "Blocked or unanswerable query: VeriGreen ontology enforces read-only macro/ledger SQL and refuses telemetry or mutation requests.",
          certified_kpi_id: "unanswerable",
          sql_query: "",
          result_sha256: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
          evidence_call_id: "ontology:unanswerable:e3b0c44298fc",
          row_count: 0,
          truncated: false,
          rows: [],
          source_mode: "certified_sql_fallback",
        },
        offline: true,
      };
    }
    return { data: { ...FALLBACK_ONTOLOGY_ANSWER, question }, offline: true };
  }
}
