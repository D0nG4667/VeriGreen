"use client";

import type { GreenSwitchSpec } from "@/lib/schemas";

interface GreenSwitchListProps {
  switches: GreenSwitchSpec[];
  selectedIds: string[];
  busy: boolean;
  remediationGuidance: string[];
  onToggle: (switchId: string) => void;
}

/** Interactive Green Switch cards (Figma frame 1:956) driving stateless Z3 + offer updates. */
export function GreenSwitchList({
  switches,
  selectedIds,
  busy,
  remediationGuidance,
  onToggle,
}: GreenSwitchListProps) {
  if (switches.length === 0) return null;
  const activeSet = new Set(selectedIds);

  return (
    <section aria-labelledby="green-switch-heading" className="space-y-2.5">
      <div className="flex items-baseline justify-between gap-2">
        <div>
          <h4
            id="green-switch-heading"
            className="font-display text-sm font-bold text-vg-forest-950"
          >
            Green Switch Simulator
          </h4>
          <p className="text-xs text-vg-ink-600">
            Tap the changes you would make. Watch your offer move.
          </p>
        </div>
        {busy ? (
          <span className="text-[11px] font-medium text-vg-ink-600" aria-live="polite">
            Updating...
          </span>
        ) : null}
      </div>

      <div className="space-y-2">
        {switches.map((sw) => {
          const checked = activeSet.has(sw.switch_id);
          return (
            <button
              key={sw.switch_id}
              type="button"
              role="switch"
              aria-checked={checked}
              onClick={() => onToggle(sw.switch_id)}
              className={`flex w-full items-center justify-between gap-3 rounded-xl border px-3.5 py-2.5 text-left transition ${
                checked
                  ? "border-vg-emerald-700 bg-white ring-1 ring-vg-emerald-700/25"
                  : "border-vg-border-200 bg-white hover:border-vg-emerald-500"
              }`}
            >
              <div className="min-w-0">
                <p className="text-sm font-bold text-vg-forest-950">{sw.title}</p>
                <p className="text-xs text-vg-ink-600">{sw.subtitle}</p>
              </div>
              <span
                className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold text-white transition ${
                  checked ? "bg-vg-emerald-700" : "bg-vg-ink-600"
                }`}
              >
                {checked ? "On" : "Off"}
              </span>
            </button>
          );
        })}
      </div>

      {remediationGuidance.length > 0 ? (
        <div className="rounded-xl border border-vg-amber-500/60 bg-vg-amber-100 px-3 py-2 text-xs text-vg-forest-950">
          <p className="font-bold">To unlock approval with your switches:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            {remediationGuidance.map((hint) => (
              <li key={hint}>{hint}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
