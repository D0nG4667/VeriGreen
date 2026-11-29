"use client";

import {
  ApiHttpError,
  type UnderwritingTransportId,
  submitConsentDecision,
  submitUnderwritingStream,
} from "@/lib/api";
import type { OpenApiUnderwriteRequest, PhaseTraceStep, UnderwriteResponse } from "@/lib/schemas";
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
  outcome: UnderwriteResponse | null;
  submittedLoanUsd: number | null;
  dataSource: ProofDataSource | null;
  transport: UnderwritingTransportId | null;
  error: string | null;
}

type FlowAction =
  | { type: "capture_started" }
  | { type: "stream_started"; loanUsd: number }
  | { type: "phase_received"; trace: PhaseTraceStep[] }
  | {
      type: "stream_succeeded";
      data: UnderwriteResponse;
      offline: boolean;
      transport: UnderwritingTransportId;
    }
  | { type: "stream_failed"; message: string }
  | { type: "consent_started" }
  | { type: "consent_settled"; data: UnderwriteResponse; offline: boolean }
  | { type: "consent_failed"; message: string }
  | { type: "reset" };

export const INITIAL_FLOW_STATE: UnderwritingFlowState = {
  phase: "idle",
  liveTrace: [],
  outcome: null,
  submittedLoanUsd: null,
  dataSource: null,
  transport: null,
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
        submittedLoanUsd: action.loanUsd,
      };
    case "phase_received":
      if (state.phase !== "streaming") return state;
      return { ...state, liveTrace: action.trace };
    case "stream_succeeded":
      return {
        ...state,
        phase: phaseAfterDecision(action.data),
        outcome: action.data,
        liveTrace: action.data.phase_trace,
        dataSource: action.offline ? "offline_parity" : "live_proof",
        transport: action.transport,
        error: null,
      };
    case "stream_failed":
      return { ...state, phase: "capturing", error: action.message };
    case "consent_started":
      if (state.phase !== "result") return state;
      return { ...state, phase: "consent", error: null };
    case "consent_settled":
      return {
        ...state,
        phase: phaseAfterDecision(action.data),
        outcome: action.data,
        dataSource: action.offline ? "offline_parity" : (state.dataSource ?? "live_proof"),
      };
    case "consent_failed":
      return { ...state, phase: "result", error: action.message };
    case "reset":
      return INITIAL_FLOW_STATE;
    default:
      return state;
  }
}

export interface UnderwritingFlowApi {
  state: UnderwritingFlowState;
  run: (payload: OpenApiUnderwriteRequest) => Promise<void>;
  decide: (approved: boolean) => Promise<void>;
  markCapturing: () => void;
  reset: () => void;
}

/** Single state-machine hook driving the borrower proof journey (replaces scattered useState). */
export function useUnderwritingFlow(
  onOutcome?: (outcome: UnderwriteResponse) => void,
): UnderwritingFlowApi {
  const [state, dispatch] = useReducer(underwritingFlowReducer, INITIAL_FLOW_STATE);
  const controllerRef = useRef<AbortController | null>(null);
  const sequenceRef = useRef<number>(0);
  const onOutcomeRef = useRef(onOutcome);
  onOutcomeRef.current = onOutcome;

  useEffect(() => {
    return () => controllerRef.current?.abort();
  }, []);

  const run = useCallback(async (payload: OpenApiUnderwriteRequest) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const seq = ++sequenceRef.current;
    dispatch({ type: "stream_started", loanUsd: payload.requested_loan_usd });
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
  }, []);

  const decide = useCallback(
    async (approved: boolean) => {
      const outcome = state.outcome;
      if (!outcome || state.phase !== "result") return;
      const seq = ++sequenceRef.current;
      dispatch({ type: "consent_started" });
      try {
        const res = await submitConsentDecision(outcome.application_id, approved, outcome);
        if (seq !== sequenceRef.current) return;
        dispatch({ type: "consent_settled", data: res.data, offline: res.offline });
        onOutcomeRef.current?.(res.data);
      } catch (err) {
        if (seq !== sequenceRef.current) return;
        dispatch({
          type: "consent_failed",
          message:
            err instanceof ApiHttpError
              ? err.message
              : "We could not record your decision. Please try again.",
        });
      }
    },
    [state.outcome, state.phase],
  );

  const markCapturing = useCallback(() => dispatch({ type: "capture_started" }), []);
  const reset = useCallback(() => {
    controllerRef.current?.abort();
    sequenceRef.current += 1;
    dispatch({ type: "reset" });
  }, []);

  return { state, run, decide, markCapturing, reset };
}
