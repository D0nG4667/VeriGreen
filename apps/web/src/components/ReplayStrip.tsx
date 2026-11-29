"use client";

import type { ReplayScenarioSummary } from "@/lib/schemas";
import { Play, ShieldCheck, XCircle } from "lucide-react";

interface ReplayStripProps {
  scenarios: ReplayScenarioSummary[];
  activeId: string | null;
  onSelect: (replayId: string) => void;
}

export function ReplayStrip({ scenarios, activeId, onSelect }: ReplayStripProps) {
  return (
    <section className="rounded-lg border border-vg-border-200 bg-vg-forest-950 p-4 text-white">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Play className="h-4 w-4 text-vg-amber-500" />
          <h2 className="font-display text-sm font-bold">
            Launch 2-Min Judge Replay (Zero API Keys Required)
          </h2>
        </div>
        <span className="font-mono text-[11px] text-vg-emerald-500">
          4 Signed Cryptographic Traces
        </span>
      </div>

      <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        {scenarios.map((item) => {
          const isApproved = item.final_decision === "APPROVED";
          const isSelected = activeId === item.replay_id;
          return (
            <button
              key={item.replay_id}
              type="button"
              onClick={() => onSelect(item.replay_id)}
              className={`rounded-md border p-2.5 text-left transition ${
                isSelected
                  ? "border-vg-amber-500 bg-vg-forest-900"
                  : "border-white/15 bg-vg-forest-900/50 hover:border-vg-emerald-500"
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-mono text-[11px] font-bold text-vg-amber-500">
                  {item.country_iso3}
                </span>
                {isApproved ? (
                  <ShieldCheck className="h-3.5 w-3.5 text-vg-emerald-500" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 text-vg-danger-600" />
                )}
              </div>
              <p className="mt-1 line-clamp-1 text-xs font-semibold text-white">{item.title}</p>
              <p className="mt-0.5 line-clamp-1 font-mono text-[11px] text-white/75 tabular-nums-strict">
                {item.outcome_label}
              </p>
            </button>
          );
        })}
      </div>
    </section>
  );
}
