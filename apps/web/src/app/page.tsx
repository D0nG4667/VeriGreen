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
  UnderwriteResponse,
} from "@/lib/schemas";
import Image from "next/image";
import { useEffect, useState } from "react";

const DEFAULT_REPLAY_ID = "lagos-coldchain-approved";

export default function HomePage() {
  const [quadrants, setQuadrants] = useState<QuadrantsResponse>(FALLBACK_QUADRANTS);
  const [quadrantsOffline, setQuadrantsOffline] = useState<boolean>(true);
  const [scenarios, setScenarios] = useState<ReplayScenarioSummary[]>(FALLBACK_REPLAY_SUMMARIES);
  const [activeReplayId, setActiveReplayId] = useState<string | null>(DEFAULT_REPLAY_ID);
  const [activeTrace, setActiveTrace] = useState<ReplayTraceResponse | null>(
    FALLBACK_REPLAY_TRACES[DEFAULT_REPLAY_ID] ?? null,
  );
  const [liveResult, setLiveResult] = useState<UnderwriteResponse | null>(null);
  const [loadNotice, setLoadNotice] = useState<string | null>(null);

  useEffect(() => {
    void getQuadrants()
      .then((res) => {
        setQuadrants(res.data);
        setQuadrantsOffline(res.offline);
      })
      .catch(() => {
        setQuadrantsOffline(true);
        setLoadNotice("Quadrant API returned an error; showing governed 231-sovereign snapshot.");
      });
    void getReplayCatalog()
      .then((res) => setScenarios(res.data))
      .catch(() => {
        setScenarios(FALLBACK_REPLAY_SUMMARIES);
      });
  }, []);

  async function handleSelectReplay(replayId: string) {
    setActiveReplayId(replayId);
    setLiveResult(null);
    try {
      const trace = await getReplayTrace(replayId);
      setActiveTrace(trace.data);
    } catch {
      setActiveTrace(FALLBACK_REPLAY_TRACES[replayId] ?? null);
    }
  }

  function handleLiveResult(result: UnderwriteResponse) {
    setActiveReplayId(null);
    setLiveResult(result);
  }

  const kpis = quadrants.headline_kpis;
  const activeMl = liveResult?.ml_scoring ?? activeTrace?.ml_scoring;
  const activeZ3 = liveResult?.z3_result ?? activeTrace?.z3_result;
  const activeCalls = liveResult?.evidence_call_ids ?? activeTrace?.evidence_call_ids ?? [];
  const activePhaseTrace = liveResult?.phase_trace ?? activeTrace?.phase_trace ?? [];

  return (
    <div className="space-y-6">
      <ReplayStrip
        scenarios={scenarios}
        activeId={activeReplayId}
        onSelect={(rid) => void handleSelectReplay(rid)}
      />

      {loadNotice ? (
        <div className="rounded border border-vg-amber-500/40 bg-vg-amber-100 px-3 py-2 text-xs text-vg-ink-900">
          {loadNotice}
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-700 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Verified Sovereigns (MECE Clean)</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {kpis.verified_sovereigns_count}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-danger-600 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Quarantined Anomalies</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {kpis.quarantined_sovereigns_count}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-amber-500 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Africa Underserved Green Alpha</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {kpis.underserved_green_alpha_africa_count}
          </p>
        </div>
        <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-500 bg-white p-4">
          <p className="text-xs font-medium text-vg-ink-600">Africa Mean Grid Carbon (Ember)</p>
          <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
            {kpis.mean_africa_ember_gco2_per_kwh.toFixed(2)} gCO2/kWh
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5 xl:col-span-4">
          <EdgeScanner onResult={handleLiveResult} sovereigns={quadrants.sovereigns} />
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
          <QuadrantChart
            sovereigns={quadrants.sovereigns}
            thresholds={quadrants.latest_median_thresholds}
            offline={quadrantsOffline}
          />
          <ShapWaterfall
            drivers={activeMl?.top_5_shap_drivers ?? []}
            z3Status={activeZ3?.z3_status ?? "SKIPPED"}
            discountBps={activeZ3?.green_rate_discount_bps ?? 0}
            violatedCovenants={activeZ3?.violated_covenants ?? []}
            evidenceCallIds={activeCalls}
            phaseTrace={activePhaseTrace}
            applicationId={liveResult?.application_id ?? null}
          />
        </div>
      </div>
    </div>
  );
}
