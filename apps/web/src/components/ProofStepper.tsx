import type { ProofStepState } from "@/lib/proof-steps";
import { Check, Minus, X } from "lucide-react";

interface ProofStepperProps {
  steps: ProofStepState[];
  heading?: string;
}

function StepBadge({ step, index }: { step: ProofStepState; index: number }) {
  const base = "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold";
  switch (step.status) {
    case "done":
      return (
        <span className={`${base} bg-vg-emerald-700 text-white`}>
          <Check className="h-4 w-4" aria-hidden="true" />
        </span>
      );
    case "failed":
      return (
        <span className={`${base} bg-vg-danger-600 text-white`}>
          <X className="h-4 w-4" aria-hidden="true" />
        </span>
      );
    case "skipped":
      return (
        <span className={`${base} bg-vg-border-200 text-vg-ink-900`}>
          <Minus className="h-4 w-4" aria-hidden="true" />
        </span>
      );
    case "active":
      return (
        <span
          className={`${base} animate-pulse motion-reduce:animate-none bg-vg-amber-500 text-vg-forest-950`}
        >
          {index + 1}
        </span>
      );
    default:
      return <span className={`${base} bg-vg-ink-600 text-white`}>{index + 1}</span>;
  }
}

const STATUS_LABEL: Record<ProofStepState["status"], string> = {
  pending: "Waiting",
  active: "In progress",
  done: "Done",
  failed: "Stopped",
  skipped: "Skipped",
};

/** Live 5-step proof checker (Figma frame 1:637) bound to real LangGraph node progress. */
export function ProofStepper({
  steps,
  heading = "Checking your proof, step by step",
}: ProofStepperProps) {
  return (
    <section aria-labelledby="proof-stepper-heading" className="space-y-2">
      <div>
        <h3
          id="proof-stepper-heading"
          className="font-display text-base font-bold text-vg-forest-950"
        >
          {heading}
        </h3>
        <p className="text-xs text-vg-ink-600">Every step is recorded so a bank can audit it.</p>
      </div>
      <ol className="space-y-2" aria-live="polite">
        {steps.map((step, idx) => {
          const cardTone =
            step.status === "active"
              ? "border-vg-amber-500/60 bg-vg-amber-100"
              : step.status === "failed"
                ? "border-vg-danger-600/50 bg-white"
                : "border-vg-border-200 bg-white";
          return (
            <li
              key={step.stepId}
              className={`flex items-center gap-3 rounded-xl border px-3 py-2.5 ${cardTone}`}
            >
              <StepBadge step={step} index={idx} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold text-vg-forest-950">{step.title}</p>
                <p className="text-[11px] text-vg-ink-600">{step.outcomeNote ?? step.detail}</p>
              </div>
              <span className="sr-only">{STATUS_LABEL[step.status]}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
