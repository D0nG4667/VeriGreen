import type { PhaseTraceStep } from "./schemas";

export type ProofStepId =
  | "read_bill"
  | "score_business"
  | "find_drivers"
  | "check_fakes"
  | "verify_rules";
export type ProofStepStatus = "pending" | "active" | "done" | "failed" | "skipped";

export interface ProofStepDefinition {
  stepId: ProofStepId;
  graphNode: string;
  tracePhases: readonly string[];
  title: string;
  detail: string;
}

export interface ProofStepState extends ProofStepDefinition {
  status: ProofStepStatus;
  outcomeNote: string | null;
}

/** Typed registry mapping LangGraph nodes to plain-language borrower copy (Figma frame 1:637). */
export const PROOF_STEP_REGISTRY: readonly ProofStepDefinition[] = [
  {
    stepId: "read_bill",
    graphNode: "plan_node",
    tracePhases: ["PLAN"],
    title: "Reading your bill",
    detail: "Checking your sector and bill basics",
  },
  {
    stepId: "score_business",
    graphNode: "execute_node",
    tracePhases: ["EXECUTE"],
    title: "Scoring your business",
    detail: "Measuring financial readiness and energy efficiency",
  },
  {
    stepId: "find_drivers",
    graphNode: "analyze_node",
    tracePhases: ["ANALYZE"],
    title: "Finding what helps most",
    detail: "Comparing against verified country market benchmarks",
  },
  {
    stepId: "check_fakes",
    graphNode: "skeptic_challenge_node",
    tracePhases: ["SKEPTIC_CHALLENGE"],
    title: "Double-checking for fakes",
    detail: "Verifying bill math, duplicates, and tamper checks",
  },
  {
    stepId: "verify_rules",
    graphNode: "coverage_gap_and_z3_finalize_gate_node",
    tracePhases: ["FINALIZE_GATE", "COVERAGE_GAP"],
    title: "Verifying the rules",
    detail: "Running the formal lending and green discount check",
  },
] as const;

const PHASE_TO_STEP: ReadonlyMap<string, ProofStepId> = new Map(
  PROOF_STEP_REGISTRY.flatMap((def) =>
    def.tracePhases.map((phase) => [phase, def.stepId] as const),
  ),
);

export const NODE_TO_STEP: ReadonlyMap<string, ProofStepId> = new Map(
  PROOF_STEP_REGISTRY.map((def) => [def.graphNode, def.stepId] as const),
);

function classify(
  stepId: ProofStepId,
  status: string,
): { status: ProofStepStatus; note: string | null } {
  const upper = status.toUpperCase();
  if (stepId === "check_fakes") {
    if (upper === "REFUTED")
      return { status: "failed", note: "Something on the bill did not add up" };
    return { status: "done", note: upper === "SURVIVED" ? "No fakes found" : null };
  }
  if (stepId === "verify_rules") {
    if (upper === "MISSING_EVIDENCE")
      return { status: "skipped", note: "Skipped: documents missing" };
    if (upper === "REJECTED") return { status: "failed", note: "A lending rule was not met" };
    if (upper === "AWAITING_CONSENT" || upper === "APPROVED")
      return { status: "done", note: "All rules proven (SAT)" };
  }
  return { status: "done", note: null };
}

/**
 * Derive honest step states from accumulated phase markers.
 * While `streaming` is true, the first unresolved step is shown as active.
 */
export function deriveProofSteps(
  phaseTrace: readonly Pick<PhaseTraceStep, "phase" | "status">[],
  streaming: boolean,
): ProofStepState[] {
  const resolved = new Map<ProofStepId, { status: ProofStepStatus; note: string | null }>();
  for (const step of phaseTrace) {
    const stepId = PHASE_TO_STEP.get(step.phase);
    if (stepId) resolved.set(stepId, classify(stepId, step.status));
  }
  const halted = Array.from(resolved.values()).some(
    (r) => r.status === "failed" || r.status === "skipped",
  );
  let activeAssigned = false;
  return PROOF_STEP_REGISTRY.map((def) => {
    const hit = resolved.get(def.stepId);
    if (hit) return { ...def, status: hit.status, outcomeNote: hit.note };
    if (halted) {
      return { ...def, status: "skipped", outcomeNote: "Not needed after an earlier stop" };
    }
    if (streaming && !activeAssigned) {
      activeAssigned = true;
      return { ...def, status: "active", outcomeNote: null };
    }
    return { ...def, status: "pending", outcomeNote: null };
  });
}
