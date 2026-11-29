"use client";

import { VERIGREEN_CHART_PALETTE } from "@/lib/palette";
import type { ShapDriver } from "@/lib/schemas";
import Link from "next/link";
import { useState } from "react";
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
  phaseTrace: Array<{ phase: string; status: string; summary?: string }>;
  applicationId?: string | null;
}

interface ShapRow {
  rowKey: string;
  shortLabel: string;
  fullLabel: string;
  axisTag: string;
  shap_impact: number;
  isPositive: boolean;
}

interface ShapTooltipPayload {
  payload?: ShapRow;
}

function ShapTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: ShapTooltipPayload[];
}) {
  const row = payload?.[0]?.payload;
  if (!active || !row) return null;
  return (
    <div className="rounded border border-vg-border-200 bg-white p-2 text-xs shadow-sm">
      <p className="font-semibold text-vg-forest-950">{row.fullLabel}</p>
      <p className="font-mono text-[11px] text-vg-ink-600 tabular-nums-strict">
        Axis: {row.axisTag} | Impact: {row.shap_impact >= 0 ? "+" : ""}
        {row.shap_impact.toFixed(4)}
      </p>
    </div>
  );
}

export function ShapWaterfall({
  drivers,
  z3Status,
  discountBps,
  violatedCovenants,
  evidenceCallIds,
  phaseTrace,
  applicationId,
}: ShapWaterfallProps) {
  const [selectedHandle, setSelectedHandle] = useState<string | null>(null);

  const chartData: ShapRow[] = drivers.map((d, idx) => {
    const axisTag =
      d.axis === "financial_access"
        ? "Access"
        : d.axis === "resource_efficiency"
          ? "SDG 12"
          : "Driver";
    const baseName = d.display_name ?? d.feature;
    const prefix = d.axis ? `[${axisTag}] ` : "";
    const rawLabel = `${prefix}${baseName}`;
    const shortLabel = rawLabel.length > 28 ? `${rawLabel.slice(0, 26)}...` : rawLabel;
    return {
      rowKey: `${d.axis ?? "all"}-${d.feature}-${idx}`,
      shortLabel,
      fullLabel: baseName,
      axisTag,
      shap_impact: Number(d.shap_impact.toFixed(4)),
      isPositive: d.shap_impact >= 0,
    };
  });

  const z3BadgeClass =
    z3Status === "SAT"
      ? "bg-vg-emerald-700 text-white"
      : z3Status === "SKIPPED"
        ? "bg-vg-amber-500 text-vg-forest-950"
        : "bg-vg-danger-600 text-white";

  const traceHref =
    applicationId && !applicationId.startsWith("offline_")
      ? `/trace?application_id=${encodeURIComponent(applicationId)}`
      : "/trace";
  const activeHandle =
    selectedHandle && evidenceCallIds.includes(selectedHandle) ? selectedHandle : null;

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
          className={`rounded px-2.5 py-1 font-mono text-xs font-bold tabular-nums-strict ${z3BadgeClass}`}
        >
          Z3 {z3Status} {z3Status === "SAT" ? `(-${discountBps} bps)` : ""}
        </span>
      </div>

      {chartData.length > 0 ? (
        <div className="mt-3 h-48 w-full">
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={170}>
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 4, right: 18, left: 10, bottom: 4 }}
            >
              <CartesianGrid stroke={VERIGREEN_CHART_PALETTE.border200} strokeDasharray="3 3" />
              <XAxis type="number" tick={{ fontSize: 10, fill: VERIGREEN_CHART_PALETTE.ink600 }} />
              <YAxis
                type="category"
                dataKey="shortLabel"
                width={175}
                tick={{ fontSize: 10, fill: VERIGREEN_CHART_PALETTE.ink900 }}
              />
              <ReferenceLine x={0} stroke={VERIGREEN_CHART_PALETTE.ink900} />
              <Tooltip content={<ShapTooltip />} />
              <Bar dataKey="shap_impact" radius={[2, 2, 2, 2]}>
                {chartData.map((row) => (
                  <Cell
                    key={row.rowKey}
                    fill={
                      row.isPositive
                        ? VERIGREEN_CHART_PALETTE.emerald700
                        : VERIGREEN_CHART_PALETTE.danger600
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : null}

      {violatedCovenants.length > 0 ? (
        <div className="mt-3 rounded border border-vg-danger-600/30 bg-vg-amber-100 px-3 py-2 text-xs text-vg-ink-900">
          <span className="font-semibold">Violated Z3 Covenants (UNSAT Core): </span>
          <span className="font-mono">{violatedCovenants.join(", ")}</span>
        </div>
      ) : null}

      <div className="mt-3 border-t border-vg-border-200 pt-3">
        <p className="text-[11px] font-semibold text-vg-ink-600 uppercase">
          5-Phase Execution Trace &amp; Clickable Evidence Handles
        </p>
        <div className="mt-2 grid gap-1.5 sm:grid-cols-2">
          {phaseTrace.map((step, idx) => (
            <div
              key={`${step.phase}-${idx}`}
              className="rounded border border-vg-border-200 bg-vg-surface-50 px-2.5 py-1.5 text-[11px]"
            >
              <span className="font-mono font-bold text-vg-forest-950">{step.phase}</span>
              <span className="ml-2 font-mono text-vg-emerald-700">[{step.status}]</span>
              {step.summary ? <p className="mt-0.5 text-vg-ink-600">{step.summary}</p> : null}
            </div>
          ))}
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {evidenceCallIds.map((cid) => {
            const active = selectedHandle === cid;
            return (
              <button
                key={cid}
                type="button"
                onClick={() => setSelectedHandle(active ? null : cid)}
                className={`rounded border px-2 py-0.5 font-mono text-[11px] transition ${
                  active
                    ? "border-vg-emerald-700 bg-vg-emerald-700 text-white"
                    : "border-vg-border-200 bg-white text-vg-ink-600 hover:border-vg-emerald-700"
                }`}
              >
                {cid}
              </button>
            );
          })}
        </div>

        {activeHandle ? (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded border border-vg-emerald-700/40 bg-vg-surface-50 px-3 py-2 text-xs">
            <div>
              <span className="font-mono font-bold text-vg-forest-950">{activeHandle}</span>
              <span className="ml-2 text-vg-ink-600">
                Bound to canonical SHA-256 REA event chain &amp; Z3 verification trace.
              </span>
            </div>
            <div className="flex gap-2">
              <Link
                href={traceHref}
                className="font-semibold text-vg-emerald-700 underline hover:text-vg-forest-950"
              >
                Inspect Hash Chain
              </Link>
              <Link
                href="/ontology"
                className="font-semibold text-vg-forest-900 underline hover:text-vg-emerald-700"
              >
                Ask Ontology
              </Link>
            </div>
          </div>
        ) : null}
      </div>
    </section>
  );
}
