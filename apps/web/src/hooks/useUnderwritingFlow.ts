"use client";

import {
  ApiHttpError,
  type UnderwritingTransportId,
  simulateGreenSwitches,
  submitConsentDecision,
  submitUnderwritingStream,
} from "@/lib/api";
import { switchesForIndustry } from "@/lib/domain-parity";
import type {
  GreenSwitchSpec,
  OpenApiUnderwriteRequest,
  PhaseTraceStep,
  SimulateSwitchesResponse,
  UnderwriteResponse,
} from "@/lib/schemas";
import { useCallback, useEffect, useReducer, useRef } from "react";

export type UnderwritingFlowPhase =
  | "idle"
  | "capturing"
  | "streaming"
  | "result"
  | "consent"
  | "committed"
  | "rejected";

export type ProofDataSource = "live_proof" | "offline_parity";

export interface UnderwritingFlowState {
  phase: UnderwritingFlowPhase;
  liveTrace: PhaseTraceStep[];
  submittedPayload: OpenApiUnderwriteRequest | null;
  outcome: UnderwriteResponse | null;
  submittedLoanUsd: number | null;
  dataSource: ProofDataSource | null;
  transport: UnderwritingTransportId | null;
  availableSwitches: GreenSwitchSpec[];
  selectedSwitchIds: string[];
  simulatingSwitches: boolean;
  switchedPreview: SimulateSwitchesResponse | null;
  error: string | null;
}

type FlowAction =
  | { type: "capture_started" }
  | { type: "stream_started"; payload: OpenApiUnderwriteRequest }
  | { type: "phase_received"; trace: PhaseTraceStep[] }
  | {
      type: "stream_succeeded";
      data: UnderwriteResponse;
      offline: boolean;
      transport: UnderwritingTransportId;
    }
  | { type: "stream_failed"; message: string }
  | { type: "switch_toggled"; nextIds: string[] }
  | { type: "switches_settled"; preview: SimulateSwitchesResponse }
  | { type: "switches_failed"; message?: string }
  | { type: "consent_started" }
  | { type: "consent_settled"; data: UnderwriteResponse; offline: boolean }
  | { type: "consent_failed"; message: string; fallbackPhase: UnderwritingFlowPhase }
  | { type: "reset" };

export const INITIAL_FLOW_STATE: UnderwritingFlowState = {
  phase: "idle",
  liveTrace: [],
  submittedPayload: null,
  outcome: null,
  submittedLoanUsd: null,
  dataSource: null,
  transport: null,
  availableSwitches: [],
  selectedSwitchIds: [],
  simulatingSwitches: false,
  switchedPreview: null,
  error: null,
};

function phaseAfterDecision(data: UnderwriteResponse): UnderwritingFlowPhase {
  if (data.final_decision === "APPROVED") return "committed";
  if (data.final_decision === "AWAITING_CONSENT") return "result";
  return "rejected";
}

/** Pure reducer: idle -> capturing -> streaming -> result -> consent -> committed | rejected. */
export function underwritingFlowReducer(
  state: UnderwritingFlowState,
  action: FlowAction,
): UnderwritingFlowState {
  switch (action.type) {
    case "capture_started":
      if (state.phase === "streaming" || state.phase === "consent") return state;
      return { ...INITIAL_FLOW_STATE, phase: "capturing" };
    case "stream_started":
      return {
        ...INITIAL_FLOW_STATE,
        phase: "streaming",
        submittedPayload: action.payload,
        submittedLoanUsd: action.payload.requested_loan_usd,
      };
    case "phase_received":
      if (state.phase !== "streaming") return state;
      return { ...state, liveTrace: action.trace };
    case "stream_succeeded": {
      const canSwitch = action.data.skeptic_verdict === "SURVIVED";
      const industry = state.submittedPayload?.industry_isic ?? "C10_AGRO_COLDCHAIN";
      return {
        ...state,
        phase: phaseAfterDecision(action.data),
        outcome: action.data,
        liveTrace: action.data.phase_trace,
        dataSource: action.offline ? "offline_parity" : "live_proof",
        transport: action.transport,
        availableSwitches: canSwitch ? switchesForIndustry(industry) : [],
        selectedSwitchIds: [],
        simulatingSwitches: false,
        switchedPreview: null,
        error: null,
      };
    }
    case "stream_failed":
      return { ...state, phase: "capturing", error: action.message };
    case "switch_toggled":
      return {
        ...state,
        selectedSwitchIds: action.nextIds,
        simulatingSwitches: true,
        error: null,
      };
    case "switches_settled":
      return {
        ...state,
        availableSwitches: action.preview.available_switches,
        switchedPreview: action.preview,
        simulatingSwitches: false,
      };
    case "switches_failed":
      return {
        ...state,
        simulatingSwitches: false,
        error: action.message ?? state.error,
      };
    case "consent_started":
      if (state.phase !== "result" && state.phase !== "rejected") return state;
      return { ...state, phase: "consent", error: null };
    case "consent_settled":
      return {
        ...state,
        phase: phaseAfterDecision(action.data),
        outcome: action.data,
        switchedPreview: null,
        dataSource: action.offline ? "offline_parity" : (state.dataSource ?? "live_proof"),
      };
    case "consent_failed":
      return { ...state, phase: action.fallbackPhase, error: action.message };
    case "reset":
      return INITIAL_FLOW_STATE;
    default:
      return state;
  }
}

export interface UnderwritingFlowApi {
  state: UnderwritingFlowState;
  run: (payload: OpenApiUnderwriteRequest) => Promise<void>;
  toggleSwitch: (switchId: string) => void;
  decide: (approved: boolean) => Promise<void>;
  markCapturing: () => void;
  reset: () => void;
}

const SWITCH_DEBOUNCE_MS = 150;

/** Single state-machine hook driving proof checks, Green Switch simulation, and HITL consent. */
export function useUnderwritingFlow(
  onOutcome?: (outcome: UnderwriteResponse) => void,
): UnderwritingFlowApi {
  const [state, dispatch] = useReducer(underwritingFlowReducer, INITIAL_FLOW_STATE);
  const stateRef = useRef(state);
  stateRef.current = state;

  const controllerRef = useRef<AbortController | null>(null);
  const simControllerRef = useRef<AbortController | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sequenceRef = useRef<number>(0);
  const simSequenceRef = useRef<number>(0);
  const onOutcomeRef = useRef(onOutcome);
  onOutcomeRef.current = onOutcome;

  const clearSwitchWork = useCallback(() => {
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    simControllerRef.current?.abort();
    simControllerRef.current = null;
    simSequenceRef.current += 1;
  }, []);

  useEffect(() => {
    return () => {
      controllerRef.current?.abort();
      clearSwitchWork();
    };
  }, [clearSwitchWork]);

  const run = useCallback(
    async (payload: OpenApiUnderwriteRequest) => {
      clearSwitchWork();
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      const seq = ++sequenceRef.current;
      dispatch({ type: "stream_started", payload });
      try {
        const res = await submitUnderwritingStream(payload, {
          signal: controller.signal,
          onPhase: (_node, trace) => {
            if (seq === sequenceRef.current) dispatch({ type: "phase_received", trace });
          },
        });
        if (seq !== sequenceRef.current) return;
        dispatch({
          type: "stream_succeeded",
          data: res.data,
          offline: res.offline,
          transport: res.transport,
        });
        onOutcomeRef.current?.(res.data);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (seq !== sequenceRef.current) return;
        dispatch({
          type: "stream_failed",
          message:
            err instanceof ApiHttpError
              ? err.message
              : "We could not check your proof. Please try again.",
        });
      }
    },
    [clearSwitchWork],
  );

  const toggleSwitch = useCallback(
    (switchId: string) => {
      const current = stateRef.current;
      if (
        !current.submittedPayload ||
        !current.outcome ||
        current.outcome.skeptic_verdict !== "SURVIVED" ||
        current.phase === "streaming" ||
        current.phase === "consent" ||
        current.phase === "committed"
      ) {
        return;
      }

      const nextSet = new Set(current.selectedSwitchIds);
      if (nextSet.has(switchId)) nextSet.delete(switchId);
      else nextSet.add(switchId);
      const nextIds = Array.from(nextSet);

      clearSwitchWork();
      dispatch({ type: "switch_toggled", nextIds });

      const runSeq = sequenceRef.current;
      const simSeq = ++simSequenceRef.current;
      const payload = current.submittedPayload;
      const outcome = current.outcome;

      debounceRef.current = setTimeout(() => {
        const controller = new AbortController();
        simControllerRef.current = controller;
        void simulateGreenSwitches(
          {
            country_iso3: outcome.country_iso3,
            industry_isic: payload.industry_isic ?? "C10_AGRO_COLDCHAIN",
            requested_loan_usd: payload.requested_loan_usd,
            monthly_verified_revenue_usd: payload.monthly_verified_revenue_usd,
            existing_monthly_debt_usd: payload.existing_monthly_debt_usd ?? 0,
            energy_spend_usd: payload.energy_spend_usd ?? 120,
            claimed_solar_share_pct: payload.claimed_solar_share_pct ?? 0,
            diesel_receipts_usd: payload.diesel_receipts_usd ?? 0,
            kwh: payload.kwh ?? null,
            unit_tariff_usd: payload.unit_tariff_usd ?? null,
            skeptic_verdict: outcome.skeptic_verdict,
            selected_switch_ids: nextIds,
            base_rate_bps: 1800,
            term_months: 12,
          },
          controller.signal,
        )
          .then((res) => {
            if (runSeq !== sequenceRef.current || simSeq !== simSequenceRef.current) return;
            dispatch({ type: "switches_settled", preview: res.data });
          })
          .catch((err: unknown) => {
            if (err instanceof DOMException && err.name === "AbortError") return;
            if (runSeq !== sequenceRef.current || simSeq !== simSequenceRef.current) return;
            dispatch({
              type: "switches_failed",
              message: err instanceof ApiHttpError ? err.message : undefined,
            });
          });
      }, SWITCH_DEBOUNCE_MS);
    },
    [clearSwitchWork],
  );

  const decide = useCallback(
    async (approved: boolean) => {
      const current = stateRef.current;
      const outcome = current.outcome;
      if (!outcome || (current.phase !== "result" && current.phase !== "rejected")) return;
      const fallbackPhase = current.phase;
      clearSwitchWork();
      const seq = ++sequenceRef.current;
      dispatch({ type: "consent_started" });

      const preview = current.switchedPreview;
      const effectiveOutcome: UnderwriteResponse = preview
        ? {
            ...outcome,
            ml_scoring: preview.ml_scoring,
            z3_result: preview.z3_result,
            offer_terms: preview.offer_terms ?? null,
            sdg12_impact: preview.sdg12_impact,
          }
        : outcome;
      const activeSwitches = current.selectedSwitchIds;

      try {
        const needsSwitchedReunderwrite =
          approved &&
          outcome.final_decision !== "AWAITING_CONSENT" &&
          current.dataSource !== "offline_parity" &&
          current.submittedPayload != null &&
          preview?.z3_result.z3_status === "SAT";

        let targetAppId = outcome.application_id;
        let baselineOutcome = effectiveOutcome;
        if (needsSwitchedReunderwrite && current.submittedPayload) {
          const basePhash = current.submittedPayload.proof_phash;
          const nextPhash =
            basePhash && !basePhash.toUpperCase().startsWith("DUPLICATE_")
              ? `${basePhash}_sw_${Date.now()}`
              : basePhash;
          const fresh = await submitUnderwritingStream({
            ...current.submittedPayload,
            selected_switch_ids: activeSwitches,
            proof_phash: nextPhash,
          });
          if (seq !== sequenceRef.current) return;
          targetAppId = fresh.data.application_id;
          baselineOutcome = fresh.data;
        }

        const res = await submitConsentDecision(
          targetAppId,
          approved,
          baselineOutcome,
          activeSwitches,
        );
        if (seq !== sequenceRef.current) return;
        dispatch({ type: "consent_settled", data: res.data, offline: res.offline });
        onOutcomeRef.current?.(res.data);
      } catch (err) {
        if (seq !== sequenceRef.current) return;
        dispatch({
          type: "consent_failed",
          fallbackPhase,
          message:
            err instanceof ApiHttpError
              ? err.message
              : "We could not record your decision. Please try again.",
        });
      }
    },
    [clearSwitchWork],
  );

  const markCapturing = useCallback(() => dispatch({ type: "capture_started" }), []);
  const reset = useCallback(() => {
    clearSwitchWork();
    controllerRef.current?.abort();
    sequenceRef.current += 1;
    dispatch({ type: "reset" });
  }, [clearSwitchWork]);

  return { state, run, toggleSwitch, decide, markCapturing, reset };
}
