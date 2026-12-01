"use client";

import type { UnderwritingFlowState } from "@/hooks/useUnderwritingFlow";
import { buildImpactCardData } from "@/lib/impact-card";
import { deriveProofSteps } from "@/lib/proof-steps";
import { AlertTriangle, FileWarning } from "lucide-react";
import { useMemo } from "react";
import { GreenSwitchList } from "./GreenSwitchList";
import { ImpactCard } from "./ImpactCard";
import { OfferCard } from "./OfferCard";
import { ProofStepper } from "./ProofStepper";
import { ScoreGauge } from "./ScoreGauge";
import { VerdictChips } from "./VerdictChips";

/** Plain-language explanations keyed by typed Z3 covenant ids (never matched by label). */
const COVENANT_COPY: Readonly<Record<string, string>> = {
  RULE_MAX_DSR_40_PCT: "Your monthly repayments would be more than 40% of your income.",
  RULE_SDG12_MIN_GREEN_SCORE_55: "Your resource efficiency score is below the 55 needed.",
  RULE_MAX_ENERGY_INTENSITY_25_PCT: "Energy costs are more than 25% of your monthly income.",
  RULE_MAX_LOAN_3X_MONTHLY_REV: "The loan is more than 3 times your monthly income.",
  RULE_SKEPTIC_PROOF_SURVIVED: "Your bill did not pass the fake-document check.",
  RULE_MIN_BANK_SPREAD_FLOOR:
    "The discounted interest rate would fall below the lender's minimum cost of funds.",
};

const ARTIFACT_COPY: Readonly<Record<string, string>> = {
  utility_bill: "A recent utility bill",
  cashflow_3m: "Three months of sales or cash records",
  esg_disclosure: "An annual sustainability or ESG disclosure",
};

interface UnderwritingResultPanelProps {
  state: UnderwritingFlowState;
  countryName: string | null;
  onToggleSwitch?: (switchId: string) => void;
  onDecide: (approved: boolean) => void;
}

function DataSourceBadge({ source }: { source: UnderwritingFlowState["dataSource"] }) {
  if (source === "live_proof") {
    return (
      <span className="rounded-full border border-vg-emerald-700/30 bg-vg-surface-50 px-2.5 py-0.5 text-[11px] font-semibold text-vg-emerald-700">
        Live proof
      </span>
    );
  }
  return (
    <span className="rounded-full border border-vg-amber-500/60 bg-vg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-vg-forest-950">
      Offline estimate
    </span>
  );
}

export function UnderwritingResultPanel({
  state,
  countryName,
  onToggleSwitch,
  onDecide,
}: UnderwritingResultPanelProps) {
  const { phase, outcome } = state;
  const streaming = phase === "streaming";
  const preview = phase !== "committed" ? state.switchedPreview : null;
  const steps = useMemo(
    () => deriveProofSteps(state.liveTrace, streaming),
    [state.liveTrace, streaming],
  );

  const effectiveOutcome = useMemo(() => {
    if (!outcome) return null;
    if (!preview) return outcome;
    return {
      ...outcome,
      ml_scoring: preview.ml_scoring,
      z3_result: preview.z3_result,
      offer_terms: preview.offer_terms ?? null,
      sdg12_impact: preview.sdg12_impact,
    };
  }, [outcome, preview]);

  const impactData = useMemo(() => {
    if (phase !== "committed" || !effectiveOutcome || !state.dataSource) return null;
    const origin = typeof window === "undefined" ? "" : window.location.origin;
    return buildImpactCardData(effectiveOutcome, state.dataSource, origin, countryName);
  }, [phase, effectiveOutcome, state.dataSource, countryName]);

  if (phase === "idle" || (phase === "capturing" && !state.error)) return null;

  const declined = Boolean(
    effectiveOutcome?.phase_trace.some(
      (step) => step.phase === "CONSENT" && step.status === "DECLINED",
    ),
  );
  const canShowSwitches =
    !declined &&
    (phase === "result" || phase === "rejected") &&
    effectiveOutcome?.skeptic_verdict === "SURVIVED" &&
    state.availableSwitches.length > 0 &&
    Boolean(onToggleSwitch);
  const canShowOffer =
    !declined &&
    (phase === "result" ||
      phase === "consent" ||
      (phase === "rejected" && preview != null && preview.z3_result.z3_status === "SAT")) &&
    effectiveOutcome?.offer_terms != null;
  const showRejection =
    phase === "rejected" &&
    effectiveOutcome != null &&
    (declined || effectiveOutcome.z3_result.z3_status !== "SAT");

  return (
    <div className="mt-4 space-y-4 rounded-xl border border-vg-border-200 bg-vg-surface-50 p-4">
      {state.error ? (
        <div
          role="alert"
          className="rounded border border-vg-danger-600/40 bg-white px-3 py-2 text-xs text-vg-danger-600"
        >
          {state.error}
        </div>
      ) : null}

      {phase !== "capturing" ? <ProofStepper steps={steps} /> : null}

      {effectiveOutcome ? (
        <section aria-labelledby="result-heading" className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 id="result-heading" className="font-display text-base font-bold text-vg-forest-950">
              Your green credit result
            </h3>
            <DataSourceBadge source={state.dataSource} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <ScoreGauge
              label="Financial Readiness"
              value={effectiveOutcome.ml_scoring.access_prob * 100}
              tone="forest"
            />
            <ScoreGauge
              label="Resource Efficiency"
              value={effectiveOutcome.ml_scoring.green_score}
              tone="emerald"
            />
          </div>
          <VerdictChips
            z3Status={effectiveOutcome.z3_result.z3_status}
            skepticVerdict={effectiveOutcome.skeptic_verdict}
          />
        </section>
      ) : null}

      {canShowSwitches && onToggleSwitch ? (
        <GreenSwitchList
          switches={state.availableSwitches}
          selectedIds={state.selectedSwitchIds}
          busy={state.simulatingSwitches}
          remediationGuidance={preview?.remediation_guidance ?? []}
          onToggle={onToggleSwitch}
        />
      ) : null}

      {canShowOffer && effectiveOutcome?.offer_terms ? (
        <OfferCard
          terms={effectiveOutcome.offer_terms}
          busy={phase === "consent" || state.simulatingSwitches}
          onAccept={() => onDecide(true)}
          onDecline={() => onDecide(false)}
        />
      ) : null}

      {showRejection && effectiveOutcome ? <RejectionNotice outcome={effectiveOutcome} /> : null}

      {impactData ? <ImpactCard data={impactData} /> : null}
    </div>
  );
}

function RejectionNotice({ outcome }: { outcome: NonNullable<UnderwritingFlowState["outcome"]> }) {
  const declined = outcome.phase_trace.some(
    (step) => step.phase === "CONSENT" && step.status === "DECLINED",
  );

  if (outcome.final_decision === "MISSING_EVIDENCE") {
    return (
      <div className="flex gap-2 rounded-xl border border-vg-amber-500/60 bg-vg-amber-100 p-3 text-xs text-vg-forest-950">
        <FileWarning className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <p className="font-bold">We need a little more proof before checking the rules</p>
          <ul className="mt-1 list-disc pl-4">
            {outcome.missing_artifacts.map((artifactId) => (
              <li key={artifactId}>{ARTIFACT_COPY[artifactId] ?? artifactId}</li>
            ))}
          </ul>
        </div>
      </div>
    );
  }

  if (declined) {
    return (
      <div className="rounded-xl border border-vg-border-200 bg-white p-3 text-xs text-vg-ink-700">
        You declined the offer. Nothing was disbursed and your decision is recorded.
      </div>
    );
  }

  const violated = outcome.z3_result.violated_covenants;
  return (
    <div className="flex gap-2 rounded-xl border border-vg-danger-600/40 bg-white p-3 text-xs text-vg-ink-900">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-vg-danger-600" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-bold text-vg-forest-950">We could not approve this offer yet</p>
        {violated.length > 0 ? (
          <ul className="list-disc pl-4">
            {violated.map((covenantId) => (
              <li key={covenantId}>{COVENANT_COPY[covenantId] ?? covenantId}</li>
            ))}
          </ul>
        ) : null}
        {outcome.skeptic_findings.length > 0 ? (
          <p className="text-vg-ink-700">{outcome.skeptic_findings.join(" ")}</p>
        ) : null}
        <p className="text-vg-ink-700">
          Try a smaller loan, add more sales records, or upload a clearer bill and check again.
        </p>
      </div>
    </div>
  );
}
