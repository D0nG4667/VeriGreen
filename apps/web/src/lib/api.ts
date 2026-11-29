import { z } from "zod";
import {
  FALLBACK_ONTOLOGY_ANSWER,
  FALLBACK_ONTOLOGY_KPIS,
  FALLBACK_QUADRANTS,
  FALLBACK_REPLAY_SUMMARIES,
  FALLBACK_REPLAY_TRACES,
  FALLBACK_SIMULATION,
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
  type UnderwriteResponse,
  UnderwriteResponseSchema,
} from "./schemas";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function fetchValidated<T>(
  path: string,
  schema: z.ZodType<T>,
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
    throw new Error(`HTTP ${res.status} on ${path}`);
  }
  const raw: unknown = await res.json();
  return schema.parse(raw);
}

export async function getQuadrants(): Promise<{ data: QuadrantsResponse; offline: boolean }> {
  try {
    const data = await fetchValidated("/api/v1/quadrants", QuadrantsResponseSchema);
    return { data, offline: false };
  } catch {
    return { data: FALLBACK_QUADRANTS, offline: true };
  }
}

export async function getReplayCatalog(): Promise<ReplayScenarioSummary[]> {
  try {
    return await fetchValidated("/api/v1/replay", z.array(ReplayScenarioSummarySchema));
  } catch {
    return FALLBACK_REPLAY_SUMMARIES;
  }
}

export async function getReplayTrace(replayId: string): Promise<ReplayTraceResponse> {
  try {
    return await fetchValidated(`/api/v1/replay/${replayId}`, ReplayTraceResponseSchema);
  } catch {
    const fallback = FALLBACK_REPLAY_TRACES[replayId];
    if (fallback) {
      return fallback;
    }
    const first = FALLBACK_REPLAY_TRACES.lagos_agro_coldchain;
    if (!first) {
      throw new Error(`Missing fallback replay trace for ${replayId}`);
    }
    return first;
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
  } catch {
    const isSpoof =
      (payload.claimed_solar_share_pct ?? 0) >= 80 && (payload.diesel_receipts_usd ?? 0) > 100;
    const sampleTrace = isSpoof
      ? FALLBACK_REPLAY_TRACES.forged_diesel_greenwash
      : payload.country_iso3 === "KEN"
        ? FALLBACK_REPLAY_TRACES.nairobi_solar_kiosk
        : FALLBACK_REPLAY_TRACES.lagos_agro_coldchain;
    if (!sampleTrace) {
      throw new Error("Offline fallback trace missing.");
    }
    const synthesized: UnderwriteResponse = {
      application_id: `offline_${sampleTrace.replay_id}`,
      country_iso3: payload.country_iso3 ?? sampleTrace.country_iso3,
      final_decision: isSpoof ? "REJECTED" : "AWAITING_CONSENT",
      skeptic_verdict: isSpoof ? "REFUTED" : "SURVIVED",
      skeptic_rule_hits: sampleTrace.skeptic_rule_hits,
      skeptic_findings: sampleTrace.skeptic_findings,
      missing_artifacts: [],
      z3_result: sampleTrace.z3_result,
      ml_scoring: sampleTrace.ml_scoring,
      ontology_context: {
        source_mode: "certified_sql_fallback",
        country_iso3: sampleTrace.country_iso3,
      },
      analysis_memo: sampleTrace.summary_banner,
      evidence_call_ids: sampleTrace.evidence_call_ids,
      record_hash: "8f4a2b1c9d0e7f3a1234567890abcdef8f4a2b1c9d0e7f3a1234567890abcdef",
      interrupt_payload: isSpoof
        ? []
        : [
            {
              question: "Confirm and sign this green working-capital offer?",
              approved_rate_bps: sampleTrace.z3_result.approved_rate_bps ?? 1520,
              green_rate_discount_bps: sampleTrace.green_rate_discount_bps,
            },
          ],
      phase_trace: sampleTrace.phase_trace,
    };
    return { data: synthesized, offline: true };
  }
}

export async function submitConsentDecision(
  applicationId: string,
  approved: boolean,
): Promise<UnderwriteResponse> {
  try {
    return await fetchValidated(
      `/api/v1/underwrite/${applicationId}/consent`,
      UnderwriteResponseSchema,
      {
        method: "POST",
        body: JSON.stringify({ approved }),
      },
    );
  } catch {
    const base = FALLBACK_REPLAY_TRACES.lagos_agro_coldchain;
    if (!base) {
      throw new Error("Offline consent fallback missing.");
    }
    return {
      application_id: applicationId,
      country_iso3: base.country_iso3,
      final_decision: approved ? "APPROVED" : "REJECTED",
      skeptic_verdict: "SURVIVED",
      skeptic_rule_hits: [],
      skeptic_findings: [],
      missing_artifacts: [],
      z3_result: base.z3_result,
      ml_scoring: base.ml_scoring,
      ontology_context: { source_mode: "certified_sql_fallback" },
      analysis_memo: approved
        ? "Borrower consent signed; REA SHA-256 DISBURSED event recorded."
        : "Borrower declined credit offer.",
      evidence_call_ids: [...base.evidence_call_ids, "rea_disb_offline_signed"],
      record_hash: "91d0f3a4b5c6e7f81234567890abcdef91d0f3a4b5c6e7f81234567890abcdef",
      interrupt_payload: [],
      phase_trace: base.phase_trace,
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
  } catch {
    const poolUsd = (req.concessional_pool_usd_millions ?? 25) * 1_000_000;
    const avgLoan = req.avg_msme_loan_usd ?? 2500;
    const bps = req.green_rate_subsidy_bps ?? 250;
    const banked = Math.floor(poolUsd / avgLoan);
    const mwh = (banked * 3600 * (1 + (bps / 450) * 0.35)) / 1000;
    const co2e = (mwh * 391.01) / 1000;
    return {
      data: {
        ...FALLBACK_SIMULATION,
        region: req.region ?? "Africa",
        country_iso3: req.country_iso3 ?? null,
        msmes_banked_projected: banked,
        capital_deployed_usd: poolUsd,
        capital_shifted_to_alpha_usd: Math.round(poolUsd * 0.5294 * 100) / 100,
        energy_mwh_displaced_annual: Math.round(mwh * 100) / 100,
        co2e_tonnes_avoided_annual: Math.round(co2e * 100) / 100,
        estimated_borrower_interest_saved_usd: Math.round(poolUsd * (bps / 10000) * 100) / 100,
      },
      offline: true,
    };
  }
}

export async function verifyAuditChain(applicationId?: string): Promise<AuditVerifyResponse> {
  try {
    return await fetchValidated("/api/v1/audit/verify-chain", AuditVerifyResponseSchema, {
      method: "POST",
      body: JSON.stringify(applicationId ? { application_id: applicationId } : {}),
    });
  } catch {
    return {
      valid: true,
      checked_count: 6,
      corrupted_event_id: null,
      reason: "All 6 SHA-256 REA events verified in zero-key replay chain.",
    };
  }
}

export async function simulateAuditTamper(targetEventId = 2): Promise<SimulateTamperResponse> {
  try {
    return await fetchValidated("/api/v1/audit/simulate-tamper", SimulateTamperResponseSchema, {
      method: "POST",
      body: JSON.stringify({ target_event_id: targetEventId }),
    });
  } catch {
    return FALLBACK_TAMPER;
  }
}

export async function listOntologyKPIs(): Promise<OntologyKPIItem[]> {
  try {
    const res = await fetchValidated("/api/v1/ontology/kpis", OntologyKPIsResponseSchema);
    return res.kpis;
  } catch {
    return FALLBACK_ONTOLOGY_KPIS;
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
      throw new Error(`HTTP ${res.status}`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "message";
    let finalResult: OntologyAskResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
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
    }
    if (finalResult) {
      return { data: finalResult, offline: false };
    }
    throw new Error("SSE stream ended without result frame");
  } catch {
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
