"use client";

import { EdgeScanner } from "@/components/EdgeScanner";
import { QuadrantChart } from "@/components/QuadrantChart";
import { ReplayStrip } from "@/components/ReplayStrip";
import { ShapWaterfall } from "@/components/ShapWaterfall";
import { getQuadrants, getReplayCatalog, getReplayTrace } from "@/lib/api";
import {
  FALLBACK_QUADRANTS,
  FALLBACK_REPLAY_SUMMARIES,
  FALLBACK_REPLAY_TRACES,
} from "@/lib/fixtures";
import type {
  QuadrantsResponse,
  ReplayScenarioSummary,
  ReplayTraceResponse,
  ShapDriver,
  UnderwriteResponse,
} from "@/lib/schemas";
import Image from "next/image";
import { useEffect, useState } from "react";

export default function HomePage() {
  const [quadrants, setQuadrants] = useState<QuadrantsResponse>(FALLBACK_QUADRANTS);
  const [scenarios, setScenarios] = useState<ReplayScenarioSummary[]>(FALLBACK_REPLAY_SUMMARIES);
  const [activeReplayId, setActiveReplayId] = useState<string | null>("lagos_agro_coldchain");
  const [activeTrace, setActiveTrace] = useState<ReplayTraceResponse | null>(
    FALLBACK_REPLAY_TRACES.lagos_agro_coldchain ?? null,
  );
  const [liveResult, setLiveResult] = useState<UnderwriteResponse | null>(null);

  useEffect(() => {
    void getQuadrants().then((res) => setQuadrants(res.data));
    void getReplayCatalog().then((items) => setScenarios(items));
  }, []);

  async function handleSelectReplay(replayId: string) {
    setActiveReplayId(replayId);
    setLiveResult(null);
    const trace = await getReplayTrace(replayId);
    setActiveTrace(trace);
  }

  function handleLiveResult(result: UnderwriteResponse) {
    setActiveReplayId(null);
    setLiveResult(result);
  }

  const kpis = quadrants.headline_kpis as {
    verified_sovereigns_count?: number;
    quarantined_sovereigns_count?: number;
    underserved_green_alpha_africa_count?: number;
    mean_africa_ember_gco2_per_kwh?: number;
  };

  const activeMl = (liveResult?.ml_scoring ?? activeTrace?.ml_scoring ?? {}) as {
    top_5_shap_drivers?: ShapDriver[];
  };
  const activeZ3 = (liveResult?.z3_result ?? activeTrace?.z3_result ?? {}) as {
    z3_status?: string;
    green_rate_discount_bps?: number;
    violated_covenants?: string[];
  };
  const activeCalls = liveResult?.evidence_call_ids ?? activeTrace?.evidence_call_ids ?? [];
  const activePhaseTrace = liveResult?.phase_trace ?? activeTrace?.phase_trace ?? [];

  return (
    <div className="space-y-6">
      <ReplayStrip
        scenarios={scenarios}
        activeId={activeReplayId}
        onSelect={(rid) => void handleSelectReplay(rid)}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-700 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Verified Sovereigns (MECE Clean)</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {Number(kpis.verified_sovereigns_count ?? 156)}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-danger-600 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Quarantined Anomalies</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {Number(kpis.quarantined_sovereigns_count ?? 75)}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-amber-500 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Africa Underserved Green Alpha</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {Number(kpis.underserved_green_alpha_africa_count ?? 18)}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-500 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Africa Mean Grid Carbon (Ember)</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {Number(kpis.mean_africa_ember_gco2_per_kwh ?? 391.01).toFixed(2)} gCO2/kWh
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5 xl:col-span-4">
          <EdgeScanner onResult={handleLiveResult} />
          <div className="overflow-hidden rounded-lg border border-vg-border-200 bg-vg-forest-950">
            <Image
              src="/brand/verigreen-hero-banner.jpg"
              alt="VeriGreen Africa & Global telemetry banner"
              width={1376}
              height={768}
              className="h-auto w-full object-cover"
            />
          </div>
        </div>

        <div className="space-y-5 lg:col-span-7 xl:col-span-8">
          <QuadrantChart sovereigns={quadrants.sovereigns} />
          <ShapWaterfall
            drivers={activeMl.top_5_shap_drivers ?? []}
            z3Status={activeZ3.z3_status ?? "SAT"}
            discountBps={Number(activeZ3.green_rate_discount_bps ?? 0)}
            violatedCovenants={activeZ3.violated_covenants ?? []}
            evidenceCallIds={activeCalls}
            phaseTrace={activePhaseTrace}
          />
        </div>
      </div>
    </div>
  );
}
