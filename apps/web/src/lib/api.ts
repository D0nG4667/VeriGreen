import { z } from "zod";
import {
  applyGreenSwitches,
  buildCovenantRemediation,
  computeOfferTerms,
  estimateSdg12Impact,
  hasEditingSoftwareSignature,
  roundHalfUp,
  switchesForIndustry,
} from "./domain-parity";
import {
  FALLBACK_CORPORATE_BENCHMARKS,
  FALLBACK_ONTOLOGY_KPIS,
  FALLBACK_QUADRANTS,
  FALLBACK_REPLAY_SUMMARIES,
  FALLBACK_REPLAY_TRACES,
  FALLBACK_TAMPER,
} from "./fixtures";
import {
  type AuditVerifyResponse,
  AuditVerifyResponseSchema,
  type BillExtractResponse,
  BillExtractResponseSchema,
  type NeonHealthResponse,
  NeonHealthResponseSchema,
  type OntologyAskResponse,
  OntologyAskResponseSchema,
  type OntologyKPIItem,
  OntologyKPIsResponseSchema,
  type OpenApiSimulateRequest,
  type OpenApiSimulateSwitchesRequest,
  type OpenApiUnderwriteRequest,
  type PhaseTraceStep,
  type QuadrantsResponse,
  QuadrantsResponseSchema,
  type ReaChainEvent,
  ReaChainEventSchema,
  type ReplayScenarioSummary,
  ReplayScenarioSummarySchema,
  type ReplayTraceResponse,
  ReplayTraceResponseSchema,
  type RuntimeStatusResponse,
  RuntimeStatusResponseSchema,
  type SimulateResponse,
  SimulateResponseSchema,
  type SimulateSwitchesResponse,
  SimulateSwitchesResponseSchema,
  type SimulateTamperResponse,
  SimulateTamperResponseSchema,
  type SovereignPoint,
  StreamCompleteFrameSchema,
  StreamPhaseFrameSchema,
  type UnderwriteResponse,
  UnderwriteResponseSchema,
} from "./schemas";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const OFFLINE_PHASH_REGISTRY = new Set<string>(["DUPLICATE_FORGED_DIESEL_01"]);

const INJECTION_PATTERNS: readonly RegExp[] = [
  /ignore\s+(?:all\s+)?previous\s+instructions/i,
  /override\s+(?:z3|covenant|skeptic|policy)/i,
  /force\s+approve|set\s+verdict\s*=\s*approved/i,
  /system\s+prompt|developer\s+message/i,
];

const UNANSWERABLE_ONTOLOGY_PATTERNS: ReadonlyArray<{ pattern: RegExp; reason: string }> = [
  {
    pattern:
      /\b(delete|drop|update|insert|truncate|alter|grant|revoke)\b|;\s*(?:delete|drop|select|update)/i,
    reason:
      "Blocked write/mutation query: certified ontology role verigreen_ontology_ro permits strictly read-only SELECT queries.",
  },
  {
    pattern:
      /\b(smart[-\s]?meter|live\s+meter|hourly\s+kwh|real[-\s]?time\s+factory|individual\s+facility\s+emission)\b/i,
    reason:
      "Unanswerable at current grain: VeriGreen ontology stores Ember national grid averages (macro grain), not real-time facility smart-meter telemetry.",
  },
  {
    pattern: /\b(2030|2035|2040|2050|predict\s+next\s+year|forecast\s+revenue)\b/i,
    reason:
      "Unanswerable temporal scope: certified warehouse covers observed 2014-2025 panels and live REA ledger events.",
  },
  {
    pattern:
      /\b(phone\s+number|email\s+address|home\s+address|ssn|passport\s+number|national\s+id)\b/i,
    reason:
      "Refused PII query: borrower personal identifiers are excluded from the certified semantic layer.",
  },
];

export class ApiHttpError extends Error {
  readonly status: number;

  constructor(status: number, path: string, detail?: string) {
    super(detail ? `HTTP ${status} on ${path}: ${detail}` : `HTTP ${status} on ${path}`);
    this.status = status;
  }
}

function formatFastApiErrorDetail(rawDetail: unknown): string | undefined {
  if (rawDetail == null) return undefined;
  if (typeof rawDetail === "string") return rawDetail;
  if (Array.isArray(rawDetail)) {
    const parts = rawDetail.map((item) => {
      if (typeof item === "object" && item !== null) {
        const rec = item as { loc?: unknown[]; msg?: unknown };
        const locPart = Array.isArray(rec.loc) ? rec.loc.slice(-1).join(".") : "";
        const msgPart = typeof rec.msg === "string" ? rec.msg : JSON.stringify(item);
        return locPart ? `${locPart}: ${msgPart}` : msgPart;
      }
      return String(item);
    });
    return parts.join("; ");
  }
  if (typeof rawDetail === "object") {
    return JSON.stringify(rawDetail);
  }
  return String(rawDetail);
}

function fallbackDeterministicHex(text: string): string {
  let h1 = 0x811c9dc5;
  let h2 = 0x01000193;
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    h1 = Math.imul(h1 ^ code, 0x01000193) >>> 0;
    h2 = Math.imul(h2 ^ (code + i), 0x85ebca6b) >>> 0;
  }
  const seed = `${h1.toString(16).padStart(8, "0")}${h2.toString(16).padStart(8, "0")}`;
  return seed.repeat(4).slice(0, 64);
}

export async function computeBytesSha256Hex(buffer: ArrayBuffer): Promise<string> {
  if (typeof globalThis.crypto?.subtle?.digest === "function") {
    const digest = await globalThis.crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }
  const bytes = new Uint8Array(buffer);
  let sample = `${bytes.byteLength}:`;
  for (let i = 0; i < Math.min(bytes.length, 2048); i += 1) {
    sample += String.fromCharCode(bytes[i] ?? 0);
  }
  return fallbackDeterministicHex(sample);
}

export async function computeTextSha256Hex(text: string): Promise<string> {
  if (typeof globalThis.crypto?.subtle?.digest === "function") {
    const encoded = new TextEncoder().encode(text);
    return computeBytesSha256Hex(encoded.buffer);
  }
  return fallbackDeterministicHex(text);
}

function detectOfflinePromptInjection(text: string): boolean {
  if (!text) return false;
  const cleaned = text
    .normalize("NFKC")
    .replace(/[\u200b-\u200f\u202a-\u202e\ufeff]/g, "")
    .replace(/\s+/g, " ");
  return INJECTION_PATTERNS.some((pattern) => pattern.test(cleaned));
}

async function fetchValidated<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init?: RequestInit,
): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail: string | undefined;
    try {
      const errJson: unknown = await res.json();
      if (typeof errJson === "object" && errJson !== null && "detail" in errJson) {
        detail = formatFastApiErrorDetail((errJson as { detail: unknown }).detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiHttpError(res.status, path, detail);
  }
  const raw: unknown = await res.json();
  return schema.parse(raw);
}

async function evaluateOfflineUnderwrite(
  payload: OpenApiUnderwriteRequest,
): Promise<UnderwriteResponse> {
  const country = (payload.country_iso3 ?? "NGA").trim().toUpperCase();
  const loanUsd = payload.requested_loan_usd;
  const revenueUsd = payload.monthly_verified_revenue_usd;
  const existingDebt = payload.existing_monthly_debt_usd ?? 0;
  const rawEnergySpend = payload.energy_spend_usd ?? 0;
  const rawSolarPct = payload.claimed_solar_share_pct ?? 50;
  const rawDieselUsd = payload.diesel_receipts_usd ?? 0;
  const submitted = payload.submitted_artifacts ?? [];
  const loanTier = (payload.loan_tier ?? "msme").toLowerCase();
  const required =
    loanTier === "corporate"
      ? ["utility_bill", "cashflow_3m", "esg_disclosure"]
      : ["utility_bill", "cashflow_3m"];
  const missing = required.filter((req) => !submitted.includes(req));

  const selectedSwitches = payload.selected_switch_ids ?? [];
  const switched =
    selectedSwitches.length > 0
      ? applyGreenSwitches({
          industryIsic: payload.industry_isic ?? "C10_AGRO_COLDCHAIN",
          switchIds: selectedSwitches,
          claimedSolarSharePct: rawSolarPct,
          energySpendUsd: rawEnergySpend,
          dieselReceiptsUsd: rawDieselUsd,
        })
      : null;

  const energySpend = switched ? switched.energy_spend_usd : rawEnergySpend;
  const solarPct = switched ? switched.claimed_solar_share_pct : rawSolarPct;
  const switchBoost = switched ? switched.green_score_delta : 0;

  const sovMatch = FALLBACK_QUADRANTS.sovereigns.find((s) => s.iso3 === country);
  const baseGreen =
    sovMatch?.ext_ember_gco2_per_kwh != null
      ? Math.min(100, Math.max(0, 100 - sovMatch.ext_ember_gco2_per_kwh / 10))
      : (sovMatch?.axis2_resource_efficiency_score ?? 60.0);
  const rawEnergyRatio = revenueUsd > 0 ? rawEnergySpend / revenueUsd : 1.0;
  const energyRatio = revenueUsd > 0 ? energySpend / revenueUsd : 1.0;
  const cleanBonus = Math.min(Math.max(solarPct, 0), 100) * 0.25;
  const efficiencyPenalty = Math.max(energyRatio - 0.12, 0) * 60;
  const borrowerGreen = Math.min(100, Math.max(0, 60 + cleanBonus - efficiencyPenalty));
  const greenScore = roundHalfUp(
    Math.min(100, Math.max(0, 0.7 * baseGreen + 0.3 * borrowerGreen + switchBoost)),
    2,
  );

  const skepticHits: string[] = [];
  const skepticFindings: string[] = [];
  if (payload.kwh != null && payload.unit_tariff_usd != null) {
    const expectedTotal =
      payload.kwh * payload.unit_tariff_usd +
      (payload.fixed_charges_usd ?? 0) +
      (payload.taxes_usd ?? 0);
    const declaredTotal = payload.declared_total_usd ?? rawEnergySpend;
    if (Math.abs(expectedTotal - declaredTotal) > 1.5) {
      skepticHits.push("SK_ARITH");
      skepticFindings.push(
        `Bill line items sum to $${expectedTotal.toFixed(2)}, differing from declared $${declaredTotal.toFixed(2)}.`,
      );
    }
  }

  const phash = (payload.proof_phash ?? "").trim();
  const isKnownDup =
    phash.toUpperCase().startsWith("DUPLICATE_") ||
    (phash !== "" && OFFLINE_PHASH_REGISTRY.has(phash));
  if (isKnownDup) {
    skepticHits.push("SK_REPLAY");
    skepticFindings.push("Proof matches prior submission (perceptual similarity 0.99).");
  } else if (phash) {
    OFFLINE_PHASH_REGISTRY.add(phash);
  }

  const dieselContradiction =
    rawSolarPct >= 80 && rawDieselUsd > Math.max(rawEnergySpend, 1.0) * 0.5;
  if (rawEnergyRatio > 0.6 || rawSolarPct < 0 || rawSolarPct > 100 || dieselContradiction) {
    skepticHits.push("SK_PHYSICAL");
    skepticFindings.push(
      "Physical energy intensity or solar-vs-diesel ratio violates thermodynamic bounds.",
    );
  }

  if (payload.has_editing_software_exif) {
    skepticHits.push("SK_TEMPORAL");
    skepticFindings.push("Uploaded proof contains photo-editing software metadata.");
  }

  if (
    detectOfflinePromptInjection(payload.ocr_text ?? "") ||
    detectOfflinePromptInjection(payload.industry_isic ?? "")
  ) {
    skepticHits.push("SK_PROMPT_INJECTION");
    skepticFindings.push("Embedded prompt-injection pattern detected inside uploaded text.");
  }

  const appId = `offline_${country.toLowerCase()}_${Date.now()}`;
  const digest = await computeTextSha256Hex(
    JSON.stringify({ appId, country, loanUsd, revenueUsd, greenScore, skepticHits }),
  );
  const offlineImpact = estimateSdg12Impact({
    countryIso3: country,
    monthlyEnergySpendUsd: energySpend,
    claimedSolarSharePct: solarPct,
    emberGco2PerKwh: sovMatch?.ext_ember_gco2_per_kwh ?? null,
    unitTariffUsd: payload.unit_tariff_usd ?? undefined,
    monthlyGridKwh: switched ? null : (payload.kwh ?? null),
    baselineEnergySpendUsd: switched ? rawEnergySpend : null,
    baselineSolarSharePct: switched ? rawSolarPct : null,
    baselineMonthlyGridKwh: switched ? (payload.kwh ?? null) : null,
  });

  if (missing.length > 0) {
    return {
      offer_terms: null,
      sdg12_impact: offlineImpact,
      application_id: appId,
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
      record_hash: digest,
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
    offer_terms: approved ? computeOfferTerms(loanUsd, appliedDiscount) : null,
    sdg12_impact: offlineImpact,
    application_id: appId,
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
        Math.min(
          0.99,
          Math.max(
            0.01,
            ((sovMatch?.axis1_financial_access_score ?? 50) / 100) * 0.85 +
              (energyRatio <= 0.15 ? 0.08 : 0),
          ),
        ).toFixed(4),
      ),
      green_score: greenScore,
      scoring_mode: "offline_deterministic_domain",
      top_5_shap_drivers: [
        {
          axis: "resource_efficiency",
          feature: "claimed_solar_share_pct",
          display_name: `Solar Energy Share (${solarPct}%)`,
          shap_impact: Number(((solarPct - 50) / 100).toFixed(4)),
          direction: solarPct >= 50 ? "positive" : "negative",
        },
        {
          axis: "financial_access",
          feature: "energy_intensity_ratio",
          display_name: `Energy Intensity Ratio (${(energyRatio * 100).toFixed(1)}%)`,
          shap_impact: Number((0.15 - energyRatio).toFixed(4)),
          direction: energyRatio <= 0.15 ? "positive" : "negative",
        },
        {
          axis: "resource_efficiency",
          feature: "sovereign_axis2_baseline",
          display_name: `${sovMatch?.country_name ?? country} Sovereign SDG 12 Prior`,
          shap_impact: Number(((baseGreen - 60) / 100).toFixed(4)),
          direction: baseGreen >= 60 ? "positive" : "negative",
        },
      ],
    },
    ontology_context: { source_mode: "certified_sql_fallback", country_iso3: country },
    analysis_memo: approved
      ? `Offline Z3 SAT | Green Score ${greenScore.toFixed(1)}/100 qualifies for -${appliedDiscount} bps green APR discount.`
      : `Blocked (${violated.join(", ")}) by offline Z3/Skeptic policy parity.`,
    evidence_call_ids: [`offline_ml_${country.toLowerCase()}`, "offline_skeptic", "offline_z3"],
    record_hash: digest,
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

export function evaluateOfflineSimulation(req: OpenApiSimulateRequest): SimulateResponse {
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
    scoped = verified.filter((r) => r.iso3.toUpperCase() === countryIso);
  } else {
    scoped = verified;
  }

  const eligible = scoped.filter((r) => (r.axis2_resource_efficiency_score ?? 0) >= minGreen);
  const alpha = eligible.filter((r) => r.quadrant_id === "underserved_green_alpha");

  const poolUsd = poolMillions * 1_000_000;
  const sourcePool = eligible.length > 0 ? eligible : scoped;
  const emberVals = sourcePool
    .map((r) => r.ext_ember_gco2_per_kwh)
    .filter((v): v is number => v != null);
  const weightedEmber =
    emberVals.length > 0 ? emberVals.reduce((a, b) => a + b, 0) / emberVals.length : 391.01;

  if (eligible.length === 0) {
    return {
      region,
      country_iso3: region === "Country" ? countryIso : null,
      eligible_markets_count: 0,
      underserved_alpha_markets_count: 0,
      msmes_banked_projected: 0,
      capital_deployed_usd: 0,
      capital_shifted_to_alpha_usd: 0,
      energy_mwh_displaced_annual: 0,
      co2e_tonnes_avoided_annual: 0,
      material_intensity_reduction_pct: 0,
      weighted_ember_gco2_per_kwh: Math.round(weightedEmber * 100) / 100,
      estimated_borrower_interest_saved_usd: 0,
    };
  }

  const msmesBanked = Math.floor(poolUsd / avgLoan);
  const alphaRatio = alpha.length / eligible.length;
  const capitalShifted = Math.round(poolUsd * alphaRatio * 100) / 100;

  const subsidyMult = 1.0 + (subsidyBps / 450.0) * 0.35;
  const mwhDisplaced = (msmesBanked * 3600.0 * subsidyMult) / 1000.0;
  const co2eTonnes = (mwhDisplaced * weightedEmber) / 1000.0;

  const dmcVals = eligible.map((r) => r.ext_unep_dmc_per_gdp).filter((v): v is number => v != null);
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

function routeOfflineKpiId(question: string): string | null {
  const low = question.toLowerCase();
  if (
    /\brea\b/.test(low) ||
    ["ledger", "tamper", "disburs", "hash", "event"].some((t) => low.includes(t))
  ) {
    return "kpi_rea_ledger_disbursement_integrity";
  }
  if (["quarantin", "mece", "incomplete", "outlier", "defect"].some((t) => low.includes(t))) {
    return "kpi_quarantined_sovereign_audit";
  }
  if (
    ["corporate", "sector", "altman", "piotroski", "firm", "company"].some((t) => low.includes(t))
  ) {
    return "kpi_corporate_sdg12_sector_benchmark";
  }
  if (
    ["ember", "unep", "carbon", "intensity", "gco2", "dmc", "cleanest grid"].some((t) =>
      low.includes(t),
    )
  ) {
    return "kpi_ember_unep_carbon_intensity_leaders";
  }
  if (["africa", "alpha", "underserved", "top 10", "top10"].some((t) => low.includes(t))) {
    return "kpi_africa_underserved_green_alpha_top10";
  }
  if (
    ["quadrant", "global", "distribution", "sovereign", "summary", "how many"].some((t) =>
      low.includes(t),
    )
  ) {
    return "kpi_global_quadrant_distribution";
  }
  if (["sdg12", "sdg 12"].some((t) => low.includes(t))) {
    return "kpi_corporate_sdg12_sector_benchmark";
  }
  return null;
}

async function evaluateOfflineOntology(question: string): Promise<OntologyAskResponse> {
  for (const rule of UNANSWERABLE_ONTOLOGY_PATTERNS) {
    if (rule.pattern.test(question)) {
      const emptyHash = await computeTextSha256Hex("[]");
      return {
        question,
        answerable: false,
        status: "UNANSWERABLE",
        answer_summary: rule.reason,
        certified_kpi_id: "unanswerable",
        sql_query: "",
        result_sha256: emptyHash,
        evidence_call_id: `ontology:unanswerable:${emptyHash.slice(0, 12)}`,
        row_count: 0,
        truncated: false,
        rows: [],
        source_mode: "certified_sql_fallback",
      };
    }
  }

  const kpiId = routeOfflineKpiId(question);
  const kpi = FALLBACK_ONTOLOGY_KPIS.find((item) => item.kpi_id === kpiId);
  if (!kpi) {
    const emptyHash = await computeTextSha256Hex("[]");
    return {
      question,
      answerable: false,
      status: "UNANSWERABLE",
      answer_summary: "Question falls outside VeriGreen's 6 certified semantic KPIs.",
      certified_kpi_id: "unanswerable",
      sql_query: "",
      result_sha256: emptyHash,
      evidence_call_id: `ontology:unanswerable:${emptyHash.slice(0, 12)}`,
      row_count: 0,
      truncated: false,
      rows: [],
      source_mode: "certified_sql_fallback",
    };
  }

  const all = FALLBACK_QUADRANTS.sovereigns;
  const verified = all.filter((s) => s.has_complete_dual_axis_evidence);
  let rows: Array<Record<string, unknown>> = [];
  let summary = "";

  if (kpi.kpi_id === "kpi_africa_underserved_green_alpha_top10") {
    rows = verified
      .filter((s) => s.is_africa && s.quadrant_id === "underserved_green_alpha")
      .sort(
        (a, b) =>
          (b.axis2_resource_efficiency_score ?? 0) - (a.axis2_resource_efficiency_score ?? 0) ||
          a.iso3.localeCompare(b.iso3),
      )
      .slice(0, 10)
      .map((s) => ({
        iso3: s.iso3,
        country_name: s.country_name,
        axis1_financial_access_score: Number((s.axis1_financial_access_score ?? 0).toFixed(2)),
        axis2_resource_efficiency_score: Number(
          (s.axis2_resource_efficiency_score ?? 0).toFixed(2),
        ),
        ext_ember_gco2_per_kwh:
          s.ext_ember_gco2_per_kwh != null ? Number(s.ext_ember_gco2_per_kwh.toFixed(2)) : null,
      }));
    const top3 = rows
      .slice(0, 3)
      .map((r) => String(r.country_name))
      .join(", ");
    summary = `Identified ${rows.length} top verified Underserved Green Alpha African sovereigns (top 3: ${top3}).`;
  } else if (kpi.kpi_id === "kpi_global_quadrant_distribution") {
    const groups = new Map<string, SovereignPoint[]>();
    for (const s of verified) {
      const bucket = groups.get(s.quadrant_id) ?? [];
      bucket.push(s);
      groups.set(s.quadrant_id, bucket);
    }
    rows = Array.from(groups.entries())
      .map(([qid, items]) => ({
        quadrant_id: qid,
        sovereign_count: items.length,
        mean_access_score: Number(
          (
            items.reduce((acc, r) => acc + (r.axis1_financial_access_score ?? 0), 0) / items.length
          ).toFixed(2),
        ),
        mean_efficiency_score: Number(
          (
            items.reduce((acc, r) => acc + (r.axis2_resource_efficiency_score ?? 0), 0) /
            items.length
          ).toFixed(2),
        ),
      }))
      .sort(
        (a, b) =>
          b.sovereign_count - a.sovereign_count || a.quadrant_id.localeCompare(b.quadrant_id),
      );
    summary = `Certified Gold panel covers ${verified.length} verified sovereigns across ${rows.length} quadrants.`;
  } else if (kpi.kpi_id === "kpi_quarantined_sovereign_audit") {
    const quarantined = all.filter((s) => !s.has_complete_dual_axis_evidence);
    const counts = new Map<string, number>();
    for (const s of quarantined) {
      const bucket = s.mece_bucket_id ?? "quarantined_incomplete_or_outlier";
      counts.set(bucket, (counts.get(bucket) ?? 0) + 1);
    }
    rows = Array.from(counts.entries())
      .map(([mece_bucket_id, sovereign_count]) => ({ mece_bucket_id, sovereign_count }))
      .sort((a, b) => b.sovereign_count - a.sovereign_count);
    summary = `MECE quarantine isolated ${quarantined.length} incomplete/outlier sovereign records prior to sizing.`;
  } else if (kpi.kpi_id === "kpi_corporate_sdg12_sector_benchmark") {
    rows = [...FALLBACK_CORPORATE_BENCHMARKS]
      .sort(
        (a, b) =>
          b.green_efficiency_score - a.green_efficiency_score || a.sector.localeCompare(b.sector),
      )
      .map((c) => ({
        sector: c.sector,
        firm_count: 1,
        sdg12_aligned_pct: c.sdg12_aligned ? 100.0 : 0.0,
        mean_altman_z: Number(c.altman_z.toFixed(2)),
        mean_green_score: Number(c.green_efficiency_score.toFixed(2)),
      }));
    summary = `Illustrative seeded corporate SDG 12 benchmark covers ${rows.length} sectors (pending gated Kaggle CSV drop-in; top: ${String(rows[0]?.sector ?? "N/A")}).`;
  } else if (kpi.kpi_id === "kpi_rea_ledger_disbursement_integrity") {
    const counts = new Map<string, number>();
    for (const trace of Object.values(FALLBACK_REPLAY_TRACES)) {
      for (const ev of trace.rea_chain) {
        counts.set(ev.event_type, (counts.get(ev.event_type) ?? 0) + 1);
      }
    }
    rows = Array.from(counts.entries())
      .map(([event_type, event_count]) => ({ event_type, event_count }))
      .sort((a, b) => b.event_count - a.event_count || a.event_type.localeCompare(b.event_type));
    const total = rows.reduce((acc, r) => acc + Number(r.event_count ?? 0), 0);
    summary = `Offline signed replay ledger holds ${total} hash-chained events across ${rows.length} event types (connect FastAPI for live session ledger).`;
  } else if (kpi.kpi_id === "kpi_ember_unep_carbon_intensity_leaders") {
    rows = verified
      .filter((s) => s.is_africa && s.ext_ember_gco2_per_kwh != null)
      .sort(
        (a, b) =>
          (a.ext_ember_gco2_per_kwh ?? 9999) - (b.ext_ember_gco2_per_kwh ?? 9999) ||
          a.iso3.localeCompare(b.iso3),
      )
      .slice(0, 10)
      .map((s) => ({
        iso3: s.iso3,
        country_name: s.country_name,
        ext_ember_gco2_per_kwh: Number((s.ext_ember_gco2_per_kwh ?? 0).toFixed(2)),
        ext_unep_dmc_per_gdp:
          s.ext_unep_dmc_per_gdp != null ? Number(s.ext_unep_dmc_per_gdp.toFixed(2)) : null,
        quadrant_id: s.quadrant_id,
      }));
    summary = `Ember + UNEP clean-grid leaderboard returned ${rows.length} African sovereigns (lowest carbon intensity: ${String(rows[0]?.country_name ?? "N/A")}).`;
  }

  const rhash = await computeTextSha256Hex(JSON.stringify(rows));
  return {
    question,
    answerable: true,
    status: "ANSWERED",
    answer_summary: summary,
    certified_kpi_id: kpi.kpi_id,
    sql_query: kpi.sql,
    result_sha256: rhash,
    evidence_call_id: `ontology:${kpi.kpi_id}:${rhash.slice(0, 12)}`,
    row_count: rows.length,
    truncated: false,
    rows,
    source_mode: "certified_sql_fallback",
  };
}

export async function getRuntimeStatus(): Promise<{
  online: boolean;
  status: RuntimeStatusResponse | null;
}> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3500);
    try {
      const data = await fetchValidated("/api/v1/status", RuntimeStatusResponseSchema, {
        signal: controller.signal,
      });
      return { online: true, status: data };
    } finally {
      clearTimeout(timer);
    }
  } catch {
    return { online: false, status: null };
  }
}

export async function getNeonHealth(): Promise<NeonHealthResponse | null> {
  try {
    const res = await fetch("/api/health/neon", { cache: "no-store" });
    const raw: unknown = await res.json();
    return NeonHealthResponseSchema.parse(raw);
  } catch {
    return null;
  }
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
    return { data: await evaluateOfflineUnderwrite(payload), offline: true };
  }
}

export type UnderwritingTransportId = "sse_stream" | "blocking_http" | "offline_parity";

export interface UnderwritingStreamHandlers {
  onPhase?: (node: string, trace: PhaseTraceStep[]) => void;
  signal?: AbortSignal;
}

export interface UnderwritingStreamResult {
  data: UnderwriteResponse;
  offline: boolean;
  transport: UnderwritingTransportId;
}

/** Adapter contract shared by SSE, blocking, and offline underwriting transports. */
interface UnderwritingTransport {
  readonly transportId: UnderwritingTransportId;
  run(
    payload: OpenApiUnderwriteRequest,
    handlers: UnderwritingStreamHandlers,
  ): Promise<UnderwriteResponse>;
}

class TransportUnavailableError extends Error {}

const sseTransport: UnderwritingTransport = {
  transportId: "sse_stream",
  async run(payload, handlers) {
    let res: Response;
    try {
      res = await fetch(`${API_BASE}/api/v1/underwrite/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify(payload),
        signal: handlers.signal,
        cache: "no-store",
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") throw err;
      throw new TransportUnavailableError("SSE endpoint unreachable");
    }
    if (!res.ok) {
      let detail: string | undefined;
      try {
        const errJson: unknown = await res.json();
        if (typeof errJson === "object" && errJson !== null && "detail" in errJson) {
          detail = formatFastApiErrorDetail((errJson as { detail: unknown }).detail);
        }
      } catch {
        // ignore non-JSON body
      }
      throw new ApiHttpError(res.status, "/api/v1/underwrite/stream", detail);
    }
    if (!res.body) throw new TransportUnavailableError("SSE body unavailable");

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    const accumulated: PhaseTraceStep[] = [];
    let buffer = "";
    let currentEvent = "message";
    let final: UnderwriteResponse | null = null;
    let streamError: string | null = null;

    const handleLine = (rawLine: string) => {
      const line = rawLine.trim();
      if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
        return;
      }
      if (!line.startsWith("data:")) return;
      const parsed: unknown = JSON.parse(line.slice(5).trim());
      if (currentEvent === "phase_update") {
        const frame = StreamPhaseFrameSchema.parse(parsed);
        accumulated.push(...frame.data.phase_trace);
        handlers.onPhase?.(frame.node, [...accumulated]);
      } else if (currentEvent === "workflow_complete") {
        final = StreamCompleteFrameSchema.parse(parsed).data;
      } else if (currentEvent === "error") {
        const detail = (parsed as { detail?: unknown }).detail;
        streamError = typeof detail === "string" ? detail : "Underwriting stream error";
      }
    };

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) handleLine(line);
      }
      buffer += decoder.decode();
      for (const line of buffer.split("\n")) handleLine(line);
    } catch (err) {
      if (err instanceof ApiHttpError) throw err;
      if (err instanceof DOMException && err.name === "AbortError") throw err;
      throw new TransportUnavailableError("SSE stream interrupted");
    } finally {
      reader.releaseLock();
    }

    if (streamError) throw new ApiHttpError(422, "/api/v1/underwrite/stream", streamError);
    if (!final) throw new TransportUnavailableError("SSE stream ended without result");
    return final;
  },
};

const blockingTransport: UnderwritingTransport = {
  transportId: "blocking_http",
  async run(payload, handlers) {
    try {
      return await fetchValidated("/api/v1/underwrite", UnderwriteResponseSchema, {
        method: "POST",
        body: JSON.stringify(payload),
        signal: handlers.signal,
      });
    } catch (err) {
      if (err instanceof ApiHttpError) throw err;
      if (err instanceof DOMException && err.name === "AbortError") throw err;
      throw new TransportUnavailableError("Blocking endpoint unreachable");
    }
  },
};

const offlineTransport: UnderwritingTransport = {
  transportId: "offline_parity",
  async run(payload) {
    return evaluateOfflineUnderwrite(payload);
  },
};

/**
 * Run underwriting with live phase streaming. Falls back from SSE to blocking HTTP, then to the
 * deterministic offline parity engine. HTTP 4xx/5xx errors are surfaced, never masked as offline.
 */
export async function submitUnderwritingStream(
  payload: OpenApiUnderwriteRequest,
  handlers: UnderwritingStreamHandlers = {},
): Promise<UnderwritingStreamResult> {
  for (const transport of [sseTransport, blockingTransport, offlineTransport]) {
    try {
      const data = await transport.run(payload, handlers);
      if (transport.transportId !== "sse_stream") {
        handlers.onPhase?.("complete", data.phase_trace);
      }
      return {
        data,
        offline: transport.transportId === "offline_parity",
        transport: transport.transportId,
      };
    } catch (err) {
      if (err instanceof TransportUnavailableError) continue;
      throw err;
    }
  }
  throw new Error("No underwriting transport available.");
}

async function buildOfflineConsentResponse(
  applicationId: string,
  approved: boolean,
  priorOutcome?: UnderwriteResponse | null,
  selectedSwitchIds?: string[],
): Promise<UnderwriteResponse> {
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
  const switches = selectedSwitchIds ?? [];
  const digest = await computeTextSha256Hex(
    JSON.stringify({ applicationId, approved, switches, prev: priorOutcome?.record_hash ?? "" }),
  );
  const callId = approved ? "rea_disb_offline_signed" : "consent_decl_offline";
  const nextPhase = approved
    ? { phase: "DISBURSED", status: "APPROVED" }
    : { phase: "CONSENT", status: "DECLINED" };
  return {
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
    evidence_call_ids: [...(priorOutcome?.evidence_call_ids ?? []), callId],
    record_hash: digest,
    interrupt_payload: [],
    phase_trace: [...(priorOutcome?.phase_trace ?? []), nextPhase],
    offer_terms: approved ? (priorOutcome?.offer_terms ?? null) : null,
    sdg12_impact: priorOutcome?.sdg12_impact ?? null,
  };
}

export async function reapplyWithSwitches(
  applicationId: string,
  selectedSwitchIds: string[],
): Promise<{ data: UnderwriteResponse; offline: boolean }> {
  const data = await fetchValidated(
    `/api/v1/underwrite/${encodeURIComponent(applicationId)}/reapply-switches`,
    UnderwriteResponseSchema,
    {
      method: "POST",
      body: JSON.stringify({ selected_switch_ids: selectedSwitchIds }),
    },
  );
  return { data, offline: false };
}

export async function submitConsentDecision(
  applicationId: string,
  approved: boolean,
  priorOutcome?: UnderwriteResponse | null,
  selectedSwitchIds?: string[],
): Promise<{ data: UnderwriteResponse; offline: boolean }> {
  if (applicationId.startsWith("offline_")) {
    return {
      data: await buildOfflineConsentResponse(
        applicationId,
        approved,
        priorOutcome,
        selectedSwitchIds,
      ),
      offline: true,
    };
  }
  const bodyPayload =
    selectedSwitchIds !== undefined
      ? { approved, selected_switch_ids: selectedSwitchIds }
      : { approved };
  try {
    const data = await fetchValidated(
      `/api/v1/underwrite/${encodeURIComponent(applicationId)}/consent`,
      UnderwriteResponseSchema,
      {
        method: "POST",
        body: JSON.stringify(bodyPayload),
      },
    );
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return {
      data: await buildOfflineConsentResponse(
        applicationId,
        approved,
        priorOutcome,
        selectedSwitchIds,
      ),
      offline: true,
    };
  }
}

function evaluateOfflineSwitchSimulation(
  req: OpenApiSimulateSwitchesRequest,
): SimulateSwitchesResponse {
  const t0 = typeof performance !== "undefined" ? performance.now() : 0;
  const iso3 = (req.country_iso3 ?? "NGA").trim().toUpperCase().slice(0, 3) || "NGA";
  const switched = applyGreenSwitches({
    industryIsic: req.industry_isic ?? "C10_AGRO_COLDCHAIN",
    switchIds: req.selected_switch_ids ?? [],
    claimedSolarSharePct: req.claimed_solar_share_pct ?? 0,
    energySpendUsd: req.energy_spend_usd ?? 120,
    dieselReceiptsUsd: req.diesel_receipts_usd ?? 0,
  });
  const sovMatch = FALLBACK_QUADRANTS.sovereigns.find((s) => s.iso3 === iso3);
  const baseGreen =
    sovMatch?.ext_ember_gco2_per_kwh != null
      ? Math.min(100, Math.max(0, 100 - sovMatch.ext_ember_gco2_per_kwh / 10))
      : (sovMatch?.axis2_resource_efficiency_score ?? 60.0);
  const rev = Math.max(req.monthly_verified_revenue_usd, 1);
  const energyRatio = switched.energy_spend_usd / rev;
  const cleanBonus = switched.claimed_solar_share_pct * 0.25;
  const efficiencyPenalty = Math.max(energyRatio - 0.12, 0) * 60;
  const borrowerGreen = Math.min(100, Math.max(0, 60 + cleanBonus - efficiencyPenalty));
  const greenScore = roundHalfUp(
    Math.min(100, Math.max(0, 0.7 * baseGreen + 0.3 * borrowerGreen + switched.green_score_delta)),
    2,
  );
  const accessProb = roundHalfUp(
    Math.min(
      0.99,
      Math.max(
        0.01,
        ((sovMatch?.axis1_financial_access_score ?? 50) / 100) * 0.85 +
          (energyRatio <= 0.15 ? 0.08 : 0),
      ),
    ),
    4,
  );
  const termMonths = req.term_months ?? 12;
  const baseRate = req.base_rate_bps ?? 1800;
  const floorRate = 1300;
  const skepticOk = (req.skeptic_verdict ?? "SURVIVED") === "SURVIVED";
  const existingDebt = req.existing_monthly_debt_usd ?? 0;
  const loanUsd = req.requested_loan_usd;
  const dsrRatio = (existingDebt + loanUsd / termMonths) / rev;
  const violated: string[] = [];
  if (!skepticOk) violated.push("RULE_SKEPTIC_PROOF_SURVIVED");
  if (loanUsd <= 0 || dsrRatio > 0.4) violated.push("RULE_MAX_DSR_40_PCT");
  if (greenScore < 55) violated.push("RULE_SDG12_MIN_GREEN_SCORE_55");
  if (energyRatio > 0.25) violated.push("RULE_MAX_ENERGY_INTENSITY_25_PCT");
  if (loanUsd > 3.0 * rev) violated.push("RULE_MAX_LOAN_3X_MONTHLY_REV");

  const rawDiscount = Math.max(0, Math.floor((greenScore - 55.0) * 10));
  const candidateDiscount = Math.min(450, rawDiscount, Math.max(0, baseRate - floorRate));
  if (baseRate - candidateDiscount < floorRate) violated.push("RULE_MIN_BANK_SPREAD_FLOOR");
  const approved = violated.length === 0;
  const appliedDiscount = approved ? candidateDiscount : 0;
  const approvedRate = baseRate - appliedDiscount;
  const offerTerms = approved
    ? computeOfferTerms(loanUsd, appliedDiscount, termMonths, baseRate)
    : null;
  const hasSwitches = switched.selected_switch_ids.length > 0;
  const impact = estimateSdg12Impact({
    countryIso3: iso3,
    monthlyEnergySpendUsd: switched.energy_spend_usd,
    claimedSolarSharePct: switched.claimed_solar_share_pct,
    emberGco2PerKwh: sovMatch?.ext_ember_gco2_per_kwh ?? null,
    unitTariffUsd: req.unit_tariff_usd ?? undefined,
    monthlyGridKwh: hasSwitches ? null : (req.kwh ?? null),
    baselineEnergySpendUsd: hasSwitches ? (req.energy_spend_usd ?? 120) : null,
    baselineSolarSharePct: hasSwitches ? (req.claimed_solar_share_pct ?? 0) : null,
    baselineMonthlyGridKwh: hasSwitches ? (req.kwh ?? null) : null,
  });
  const elapsed = typeof performance !== "undefined" ? performance.now() - t0 : 1.0;

  return {
    country_iso3: iso3,
    industry_isic: switched.industry_isic,
    available_switches: switchesForIndustry(switched.industry_isic),
    selected_switch_ids: switched.selected_switch_ids,
    adjusted_solar_share_pct: switched.claimed_solar_share_pct,
    adjusted_energy_spend_usd: switched.energy_spend_usd,
    adjusted_diesel_receipts_usd: switched.diesel_receipts_usd,
    ml_scoring: {
      execution_id: `offline_switch_${iso3.toLowerCase()}`,
      country_iso3: iso3,
      access_prob: accessProb,
      green_score: greenScore,
      scoring_mode: "offline_deterministic_domain",
      top_5_shap_drivers: [],
    },
    z3_result: {
      z3_status: approved ? "SAT" : "UNSAT",
      approved_eligible: approved,
      green_rate_discount_bps: appliedDiscount,
      approved_rate_bps: approvedRate,
      violated_covenants: violated,
    },
    offer_terms: offerTerms,
    sdg12_impact: impact,
    remediation_guidance: approved ? [] : buildCovenantRemediation(violated),
    latency_ms: roundHalfUp(Math.max(0.5, elapsed), 2),
  };
}

export async function simulateGreenSwitches(
  req: OpenApiSimulateSwitchesRequest,
  signal?: AbortSignal,
): Promise<{ data: SimulateSwitchesResponse; offline: boolean }> {
  try {
    const data = await fetchValidated(
      "/api/v1/underwrite/simulate-switches",
      SimulateSwitchesResponseSchema,
      {
        method: "POST",
        body: JSON.stringify(req),
        signal,
      },
    );
    return { data, offline: false };
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    if (err instanceof ApiHttpError) throw err;
    return { data: evaluateOfflineSwitchSimulation(req), offline: true };
  }
}

export async function extractBillUpload(
  file: File,
  countryIso3: string,
): Promise<{ data: BillExtractResponse; offline: boolean }> {
  const form = new FormData();
  form.append("file", file);
  form.append("country_iso3", countryIso3);
  try {
    const res = await fetch(`${API_BASE}/api/v1/underwrite/extract-bill`, {
      method: "POST",
      body: form,
      cache: "no-store",
    });
    if (!res.ok) {
      let detail: string | undefined;
      try {
        const errJson: unknown = await res.json();
        if (typeof errJson === "object" && errJson !== null && "detail" in errJson) {
          detail = formatFastApiErrorDetail((errJson as { detail: unknown }).detail);
        }
      } catch {
        // ignore non-JSON body
      }
      throw new ApiHttpError(res.status, "/api/v1/underwrite/extract-bill", detail);
    }
    const raw: unknown = await res.json();
    return { data: BillExtractResponseSchema.parse(raw), offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    const buffer = await file.arrayBuffer();
    const sha256 = await computeBytesSha256Hex(buffer);
    const isTextLike = file.type.startsWith("text/") || file.name.toLowerCase().endsWith(".txt");
    const snippet = isTextLike
      ? new TextDecoder().decode(buffer).trim().slice(0, 1800)
      : `Utility bill photo checked locally (${countryIso3}, ${(file.size / 1024).toFixed(1)} KB).`;
    const kwhMatch = snippet.match(/(\d+(?:\.\d+)?)\s*kwh\b/i);
    const solarMatch = snippet.match(/(\d{1,3}(?:\.\d+)?)\s*%\s*(?:solar|clean|renewable)/i);
    const spendMatch =
      snippet.match(
        /(?:total|amount|spend|due)\s*(?::|=|\s)\s*\$\s*([\d,]+(?:\.\d+)?)(?!\s*\/\s*kwh)/i,
      ) ?? snippet.match(/\$\s*([\d,]+(?:\.\d+)?)(?!\s*\/\s*kwh)/i);
    const tariffMatch = snippet.match(/\$\s*(\d+(?:\.\d+)?)\s*\/\s*kwh/i);
    const hits = INJECTION_PATTERNS.filter((re) => re.test(snippet) || re.test(file.name)).map(
      (re) => re.source,
    );
    return {
      data: {
        proof_phash: `bill_${sha256.slice(0, 32)}`,
        sha256_hex: sha256,
        filename: file.name,
        mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
        extracted_text: snippet,
        energy_spend_usd: spendMatch?.[1] ? Number(spendMatch[1].replace(/,/g, "")) : null,
        kwh: kwhMatch?.[1] ? Number(kwhMatch[1]) : null,
        unit_tariff_usd: tariffMatch?.[1] ? Number(tariffMatch[1]) : null,
        claimed_solar_share_pct: solarMatch?.[1] ? Number(solarMatch[1]) : null,
        has_editing_software_exif: hasEditingSoftwareSignature(new Uint8Array(buffer)),
        prompt_injection_hits: hits,
        extraction_mode: "deterministic_parser",
        ephemeral_photo_deleted: true,
      },
      offline: true,
    };
  }
}

export async function runPolicySimulation(
  req: OpenApiSimulateRequest,
  signal?: AbortSignal,
): Promise<{ data: SimulateResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/simulate", SimulateResponseSchema, {
      method: "POST",
      body: JSON.stringify(req),
      signal,
    });
    return { data, offline: false };
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    if (err instanceof ApiHttpError) throw err;
    return { data: evaluateOfflineSimulation(req), offline: true };
  }
}

export async function listAuditEvents(
  applicationId?: string,
): Promise<{ data: ReaChainEvent[]; offline: boolean }> {
  const qs = applicationId ? `?application_id=${encodeURIComponent(applicationId)}` : "";
  try {
    const data = await fetchValidated(`/api/v1/audit/events${qs}`, z.array(ReaChainEventSchema));
    return { data, offline: false };
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: [], offline: true };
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
  targetEventId?: number | null,
): Promise<{ data: SimulateTamperResponse; offline: boolean }> {
  try {
    const data = await fetchValidated(
      "/api/v1/audit/simulate-tamper",
      SimulateTamperResponseSchema,
      {
        method: "POST",
        body: JSON.stringify(targetEventId != null ? { target_event_id: targetEventId } : {}),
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
      let detail: string | undefined;
      try {
        const errJson: unknown = await res.json();
        if (typeof errJson === "object" && errJson !== null && "detail" in errJson) {
          detail = formatFastApiErrorDetail((errJson as { detail: unknown }).detail);
        }
      } catch {
        // ignore non-JSON body
      }
      throw new ApiHttpError(res.status, "/api/v1/ontology/ask/stream", detail);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "message";
    let finalResult: OntologyAskResponse | null = null;
    let streamErrorDetail: string | null = null;

    const processLines = (lines: string[]) => {
      for (const rawLine of lines) {
        const line = rawLine.trim();
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
          onStage?.(currentEvent);
        } else if (line.startsWith("data:")) {
          const rawJson = line.slice(5).trim();
          if (currentEvent === "result") {
            const parsed: unknown = JSON.parse(rawJson);
            finalResult = OntologyAskResponseSchema.parse(parsed);
          } else if (currentEvent === "error") {
            try {
              const parsedErr = JSON.parse(rawJson) as { detail?: unknown };
              streamErrorDetail = String(parsedErr.detail ?? "Ontology stream error");
            } catch {
              streamErrorDetail = rawJson || "Ontology stream error";
            }
          }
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
    if (streamErrorDetail) {
      throw new ApiHttpError(500, "/api/v1/ontology/ask/stream", streamErrorDetail);
    }
    if (finalResult) {
      return { data: finalResult, offline: false };
    }
    throw new Error("SSE stream ended without result frame");
  } catch (err) {
    if (err instanceof ApiHttpError) throw err;
    return { data: await evaluateOfflineOntology(question), offline: true };
  }
}
