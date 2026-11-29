"use client";

import type { ShapDriver } from "@/lib/schemas";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface ShapWaterfallProps {
  drivers: ShapDriver[];
  z3Status: string;
  discountBps: number;
  violatedCovenants: string[];
  evidenceCallIds: string[];
  phaseTrace: Array<Record<string, unknown>>;
}

export function ShapWaterfall({
  drivers,
  z3Status,
  discountBps,
  violatedCovenants,
  evidenceCallIds,
  phaseTrace,
}: ShapWaterfallProps) {
  const chartData = drivers.map((d) => ({
    label: (d.display_name ?? d.feature).slice(0, 26),
    shap_impact: Number(d.shap_impact.toFixed(4)),
    isPositive: d.shap_impact >= 0,
  }));

  return (
    <section className="rounded-lg border border-vg-border-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-sm font-bold text-vg-forest-950">
            Off-Context SHAP Drivers &amp; Z3 Covenant Proof
          </h3>
          <p className="text-xs text-vg-ink-600">
            Deterministic feature attribution paired with clickable REA lineage citations
          </p>
        </div>
        <span
          className={`rounded px-2.5 py-1 font-mono text-xs font-bold tabular-nums-strict ${
            z3Status === "SAT" ? "bg-vg-emerald-700 text-white" : "bg-vg-danger-600 text-white"
          }`}
        >
          Z3 {z3Status} {z3Status === "SAT" ? `(-${discountBps} bps)` : ""}
        </span>
      </div>

      {chartData.length > 0 ? (
        <div className="mt-3 h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 4, right: 18, left: 10, bottom: 4 }}
            >
              <CartesianGrid stroke="#D3E3DB" strokeDasharray="3 3" />
              <XAxis type="number" tick={{ fontSize: 10, fill: "#4A6157" }} />
              <YAxis
                type="category"
                dataKey="label"
                width={150}
                tick={{ fontSize: 10, fill: "#11221B" }}
              />
              <ReferenceLine x={0} stroke="#11221B" />
              <Tooltip />
              <Bar dataKey="shap_impact" radius={[2, 2, 2, 2]}>
                {chartData.map((row) => (
                  <Cell key={row.label} fill={row.isPositive ? "#0D7A4E" : "#C83E37"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : null}

      {violatedCovenants.length > 0 ? (
        <div className="mt-3 rounded border border-vg-danger-600/30 bg-vg-amber-100 px-3 py-2 text-xs text-vg-ink-900">
          <span className="font-semibold">Minimal Z3 UNSAT Core: </span>
          <span className="font-mono">{violatedCovenants.join(", ")}</span>
        </div>
      ) : null}

      <div className="mt-3 border-t border-vg-border-200 pt-3">
        <p className="text-[11px] font-semibold text-vg-ink-600 uppercase">
          5-Phase Execution Trace &amp; Cryptographic Evidence Handles
        </p>
        <div className="mt-2 grid gap-1.5 sm:grid-cols-2">
          {phaseTrace.map((step, idx) => (
            <div
              key={`${String(step.phase ?? idx)}-${idx}`}
              className="rounded border border-vg-border-200 bg-vg-surface-50 px-2.5 py-1.5 text-[11px]"
            >
              <span className="font-mono font-bold text-vg-forest-950">
                {String(step.phase ?? "PHASE")}
              </span>
              <span className="ml-2 font-mono text-vg-emerald-700">
                [{String(step.status ?? "ok")}]
              </span>
              {step.summary ? (
                <p className="mt-0.5 text-vg-ink-600">{String(step.summary)}</p>
              ) : null}
            </div>
          ))}
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {evidenceCallIds.map((cid) => (
            <span
              key={cid}
              className="rounded border border-vg-border-200 bg-white px-2 py-0.5 font-mono text-[11px] text-vg-ink-600"
            >
              {cid}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
