"use client";

import { QUADRANT_COLORS, VERIGREEN_CHART_PALETTE } from "@/lib/palette";
import type { SovereignPoint } from "@/lib/schemas";
import { useState } from "react";
import {
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface QuadrantChartProps {
  sovereigns: SovereignPoint[];
  thresholds?: { axis1_access: number; axis2_efficiency: number };
  offline?: boolean;
}

interface TooltipPayloadEntry {
  payload?: SovereignPoint;
}

function CustomTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: TooltipPayloadEntry[];
}) {
  const point = payload?.[0]?.payload;
  if (!active || !point) return null;

  return (
    <div className="rounded border border-vg-border-200 bg-white p-2.5 text-xs shadow-sm">
      <p className="font-bold text-vg-forest-950">
        {point.country_name} ({point.iso3})
      </p>
      <p className="font-medium text-vg-emerald-700">{point.verigreen_quadrant}</p>
      <div className="mt-1 space-y-0.5 font-mono text-[11px] text-vg-ink-600 tabular-nums-strict">
        <p>Financial Access: {(point.axis1_financial_access_score ?? 0).toFixed(1)} / 100</p>
        <p>SDG 12 Efficiency: {(point.axis2_resource_efficiency_score ?? 0).toFixed(1)} / 100</p>
        {point.ext_ember_gco2_per_kwh != null ? (
          <p>Ember Grid: {point.ext_ember_gco2_per_kwh.toFixed(1)} gCO2/kWh</p>
        ) : null}
      </div>
    </div>
  );
}

export function QuadrantChart({ sovereigns, thresholds, offline }: QuadrantChartProps) {
  const [scope, setScope] = useState<"Africa" | "Global">("Africa");

  const medianAccess = thresholds?.axis1_access ?? 53.53;
  const medianEfficiency = thresholds?.axis2_efficiency ?? 60.02;

  const verified = sovereigns.filter(
    (row) =>
      row.has_complete_dual_axis_evidence &&
      row.axis1_financial_access_score != null &&
      row.axis2_resource_efficiency_score != null &&
      (scope === "Global" || row.is_africa),
  );

  return (
    <section className="rounded-lg border border-vg-border-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-sm font-bold text-vg-forest-950">
              Dual-Axis Capital Allocation Quadrants ({scope}: {verified.length} Verified)
            </h3>
            {offline !== undefined ? (
              <span
                className={`rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                  offline
                    ? "border-vg-amber-500/50 bg-vg-amber-100 text-vg-forest-950"
                    : "border-vg-emerald-700/30 bg-vg-surface-50 text-vg-emerald-700"
                }`}
              >
                {offline ? "Offline Snapshot" : "Live FastAPI SSOT"}
              </span>
            ) : null}
          </div>
          <p className="text-xs text-vg-ink-600">
            Verified sovereigns after MECE quarantine: Financial Access (median{" "}
            {medianAccess.toFixed(2)}) vs. SDG 12 Efficiency (median {medianEfficiency.toFixed(2)})
          </p>
        </div>
        <div className="inline-flex rounded border border-vg-border-200 bg-vg-surface-50 p-0.5 text-xs">
          {(["Africa", "Global"] as const).map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => setScope(opt)}
              className={`rounded px-2.5 py-1 font-semibold transition ${
                scope === opt ? "bg-vg-forest-950 text-white" : "text-vg-ink-600"
              }`}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-3 h-64 w-full">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={220}>
          <ScatterChart margin={{ top: 12, right: 16, bottom: 16, left: 4 }}>
            <CartesianGrid stroke={VERIGREEN_CHART_PALETTE.border200} strokeDasharray="3 3" />
            <XAxis
              type="number"
              dataKey="axis1_financial_access_score"
              name="Financial Access"
              domain={[0, 100]}
              tick={{ fontSize: 11, fill: VERIGREEN_CHART_PALETTE.ink600 }}
              label={{
                value: "Axis 1: Financial Access (0-100)",
                position: "insideBottom",
                offset: -8,
                fontSize: 11,
                fill: VERIGREEN_CHART_PALETTE.ink600,
              }}
            />
            <YAxis
              type="number"
              dataKey="axis2_resource_efficiency_score"
              name="Resource Efficiency"
              domain={[0, 100]}
              tick={{ fontSize: 11, fill: VERIGREEN_CHART_PALETTE.ink600 }}
              label={{
                value: "Axis 2: SDG 12 Score",
                angle: -90,
                position: "insideLeft",
                fontSize: 11,
                fill: VERIGREEN_CHART_PALETTE.ink600,
              }}
            />
            <ReferenceLine
              x={medianAccess}
              stroke={VERIGREEN_CHART_PALETTE.ink600}
              strokeDasharray="4 4"
            />
            <ReferenceLine
              y={medianEfficiency}
              stroke={VERIGREEN_CHART_PALETTE.ink600}
              strokeDasharray="4 4"
            />
            <Tooltip cursor={{ strokeDasharray: "3 3" }} content={<CustomTooltip />} />
            <Scatter name="Verified Sovereigns" data={verified}>
              {verified.map((entry) => (
                <Cell
                  key={entry.iso3}
                  fill={QUADRANT_COLORS[entry.quadrant_id] ?? VERIGREEN_CHART_PALETTE.slate500}
                  fillOpacity={0.9}
                />
              ))}
            </Scatter>
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-vg-ink-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-quad-alpha" />
          Underserved Green Alpha
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-quad-leader" />
          Green Leaders
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-quad-brown" />
          Brown Incumbents
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-quad-priority" />
          Structural Priority
        </span>
      </div>
    </section>
  );
}
