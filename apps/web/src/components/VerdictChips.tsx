type ChipTone = "pass" | "caution" | "fail";

const TONE_CLASS: Record<ChipTone, string> = {
  pass: "border-vg-emerald-700/30 bg-vg-surface-50 text-vg-forest-950",
  caution: "border-vg-amber-500/60 bg-vg-amber-100 text-vg-forest-950",
  fail: "border-vg-danger-600 bg-vg-danger-600 text-white",
};

function z3Tone(status: string): ChipTone {
  if (status === "SAT") return "pass";
  if (status === "UNSAT") return "fail";
  return "caution";
}

function skepticTone(verdict: string): ChipTone {
  if (verdict === "SURVIVED") return "pass";
  if (verdict === "REFUTED") return "fail";
  return "caution";
}

interface VerdictChipsProps {
  z3Status: string;
  skepticVerdict: string;
}

/** Z3 and Skeptic status chips: SKIPPED/INCOMPLETE amber, UNSAT/REFUTED danger. */
export function VerdictChips({ z3Status, skepticVerdict }: VerdictChipsProps) {
  return (
    <div className="flex flex-wrap gap-1.5">
      <span
        className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-bold ${TONE_CLASS[z3Tone(z3Status)]}`}
      >
        Z3: {z3Status}
      </span>
      <span
        className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-bold ${TONE_CLASS[skepticTone(skepticVerdict)]}`}
      >
        Skeptic: {skepticVerdict}
      </span>
    </div>
  );
}
