"use client";

import { ApiHttpError, getQuadrants, runPolicySimulation } from "@/lib/api";
import { FALLBACK_QUADRANTS, FALLBACK_SIMULATION } from "@/lib/fixtures";
import { VERIGREEN_CHART_PALETTE } from "@/lib/palette";
import type { SimulateResponse, SovereignPoint } from "@/lib/schemas";
import { AlertCircle, Info } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function SimulatorPage() {
  const [region, setRegion] = useState<"Africa" | "Global" | "Country">("Africa");
  const [countryIso3, setCountryIso3] = useState<string>("KEN");
  const [poolMillions, setPoolMillions] = useState<number>(25);
  const [subsidyBps, setSubsidyBps] = useState<number>(250);
  const [minGreenScore, setMinGreenScore] = useState<number>(55);
  const [avgLoanUsd, setAvgLoanUsd] = useState<number>(2500);
  const [sovereigns, setSovereigns] = useState<SovereignPoint[]>(FALLBACK_QUADRANTS.sovereigns);
  const [result, setResult] = useState<SimulateResponse>(FALLBACK_SIMULATION);
  const [offline, setOffline] = useState<boolean>(true);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  useEffect(() => {
    void getQuadrants()
      .then((res) => setSovereigns(res.data.sovereigns))
      .catch(() => {
        setSovereigns(FALLBACK_QUADRANTS.sovereigns);
      });
  }, []);

  const { africaVerified, globalVerified } = useMemo(() => {
    const verified = sovereigns
      .filter((s) => s.has_complete_dual_axis_evidence)
      .sort((a, b) => a.country_name.localeCompare(b.country_name));
    return {
      africaVerified: verified.filter((s) => s.is_africa),
      globalVerified: verified.filter((s) => !s.is_africa),
    };
  }, [sovereigns]);

  const selectedCountryRecord = useMemo(
    () => sovereigns.find((s) => s.iso3.toUpperCase() === countryIso3.toUpperCase()) ?? null,
    [sovereigns, countryIso3],
  );

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setErrorBanner(null);
      void runPolicySimulation(
        {
          region,
          country_iso3: region === "Country" ? countryIso3 : null,
          concessional_pool_usd_millions: poolMillions,
          green_rate_subsidy_bps: subsidyBps,
          min_green_score_threshold: minGreenScore,
          avg_msme_loan_usd: avgLoanUsd,
        },
        controller.signal,
      )
        .then((res) => {
          setResult(res.data);
          setOffline(res.offline);
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setErrorBanner(
            err instanceof ApiHttpError
              ? err.message
              : "Could not complete policy simulation request.",
          );
        });
    }, 140);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [region, countryIso3, poolMillions, subsidyBps, minGreenScore, avgLoanUsd]);

  const capitalChart = [
    {
      label: "Total Pool ($M)",
      amount_m: Number((result.capital_deployed_usd / 1_000_000).toFixed(2)),
    },
    {
      label: "Underserved Alpha ($M)",
      amount_m: Number((result.capital_shifted_to_alpha_usd / 1_000_000).toFixed(2)),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-mono text-xs font-semibold text-vg-emerald-700 uppercase">
            Regulator &amp; Bank Allocation Simulator
          </p>
          <h1 className="font-display text-2xl font-bold text-vg-forest-950">
            What-If Concessional Pool, Subsidy &amp; SDG 12 Impact
          </h1>
        </div>
        <span
          className={`rounded border px-3 py-1 font-mono text-xs font-semibold ${
            offline
              ? "border-vg-amber-500/50 bg-vg-amber-100 text-vg-forest-950"
              : "border-vg-emerald-700/30 bg-white text-vg-emerald-700"
          }`}
        >
          {offline ? "Offline: Browser Parity Engine" : "Online: Live FastAPI SSOT Engine"}
        </span>
      </div>

      {errorBanner ? (
        <div className="rounded border border-vg-danger-600/40 bg-vg-amber-100 px-3 py-2 text-xs text-vg-danger-600">
          {errorBanner}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-4 rounded-lg border border-vg-border-200 bg-white p-5 lg:col-span-5">
          <div>
            <p className="block text-xs font-semibold text-vg-ink-600 uppercase">Target Scope</p>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {(["Africa", "Global", "Country"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setRegion(item)}
                  className={`rounded border px-3 py-1.5 text-xs font-semibold ${
                    region === item
                      ? "border-vg-forest-950 bg-vg-forest-950 text-white"
                      : "border-vg-border-200 bg-vg-surface-50 text-vg-ink-600"
                  }`}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>

          {region === "Country" ? (
            <label className="block text-xs">
              <span className="font-semibold text-vg-ink-600">
                ISO-3 Verified Sovereign ({africaVerified.length} Africa, {globalVerified.length}{" "}
                Global)
              </span>
              <select
                value={countryIso3}
                onChange={(e) => setCountryIso3(e.target.value)}
                className="mt-1 w-full rounded border border-vg-border-200 bg-white px-3 py-2 font-mono text-xs text-vg-ink-900"
              >
                <optgroup label={`Africa (${africaVerified.length} Verified)`}>
                  {africaVerified.map((s) => (
                    <option key={s.iso3} value={s.iso3}>
                      {s.iso3} - {s.country_name} (SDG 12:{" "}
                      {(s.axis2_resource_efficiency_score ?? 0).toFixed(1)})
                    </option>
                  ))}
                </optgroup>
                <optgroup label={`Global (${globalVerified.length} Verified)`}>
                  {globalVerified.map((s) => (
                    <option key={s.iso3} value={s.iso3}>
                      {s.iso3} - {s.country_name} (SDG 12:{" "}
                      {(s.axis2_resource_efficiency_score ?? 0).toFixed(1)})
                    </option>
                  ))}
                </optgroup>
              </select>
            </label>
          ) : null}

          <label className="block text-xs">
            <div className="flex justify-between font-semibold text-vg-ink-600">
              <span>Concessional Credit Pool</span>
              <span className="font-mono text-vg-forest-950 tabular-nums-strict">
                ${poolMillions}M USD
              </span>
            </div>
            <input
              type="range"
              min={5}
              max={250}
              step={5}
              value={poolMillions}
              onChange={(e) => setPoolMillions(Number(e.target.value))}
              className="mt-2 w-full accent-vg-emerald-700"
            />
          </label>

          <label className="block text-xs">
            <div className="flex justify-between font-semibold text-vg-ink-600">
              <span>Green Rate Discount Cap (Z3 Bounded)</span>
              <span className="font-mono text-vg-forest-950 tabular-nums-strict">
                {subsidyBps} bps
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={450}
              step={25}
              value={subsidyBps}
              onChange={(e) => setSubsidyBps(Number(e.target.value))}
              className="mt-2 w-full accent-vg-amber-500"
            />
          </label>

          <label className="block text-xs">
            <div className="flex justify-between font-semibold text-vg-ink-600">
              <span>Minimum SDG 12 Resource Threshold</span>
              <span className="font-mono text-vg-forest-950 tabular-nums-strict">
                {minGreenScore} / 100
              </span>
            </div>
            <input
              type="range"
              min={50}
              max={85}
              step={5}
              value={minGreenScore}
              onChange={(e) => setMinGreenScore(Number(e.target.value))}
              className="mt-2 w-full accent-vg-emerald-700"
            />
          </label>

          <label className="block text-xs">
            <div className="flex justify-between font-semibold text-vg-ink-600">
              <span>Average Working-Capital Loan</span>
              <span className="font-mono text-vg-forest-950 tabular-nums-strict">
                ${avgLoanUsd.toLocaleString()}
              </span>
            </div>
            <input
              type="range"
              min={500}
              max={10000}
              step={500}
              value={avgLoanUsd}
              onChange={(e) => setAvgLoanUsd(Number(e.target.value))}
              className="mt-2 w-full accent-vg-emerald-700"
            />
          </label>

          <div className="rounded-md border border-vg-border-200 bg-vg-surface-50 p-3 text-[11px] text-vg-ink-600">
            <div className="flex items-center gap-1.5 font-semibold text-vg-forest-950">
              <Info className="h-3.5 w-3.5 text-vg-emerald-700" />
              <span>Data Grounding vs. Scenario Assumptions</span>
            </div>
            <p className="mt-1">
              <strong className="text-vg-ink-900">Official Data Anchors:</strong> Market counts (47
              Africa / 156 Global verified), quadrant tiers, Ember grid carbon intensity (gCO2/kWh),
              and UNEP SDG 12.2.2 DMC/GDP are sourced live from World Bank API v2, OWID UNEP, and
              OWID Ember.
            </p>
            <p className="mt-1">
              <strong className="text-vg-ink-900">Modelled Scenario Formulas:</strong> MSMEs banked
              (pool / avg loan), unweighted alpha-market share, annual displaced energy (3,600
              kWh/MSME baseline scaled by subsidy), material drop, and simple annual interest
              savings are policy projections rather than metered firm telemetry.
            </p>
          </div>
        </section>

        <section className="space-y-5 lg:col-span-7">
          {result.eligible_markets_count === 0 ? (
            <div className="flex items-start gap-2.5 rounded-lg border border-vg-amber-500/50 bg-vg-amber-100 p-4 text-xs text-vg-ink-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-vg-forest-950" />
              <div>
                <p className="font-bold text-vg-forest-950">
                  Zero Markets Qualify at SDG 12 Threshold {minGreenScore}/100
                </p>
                <p className="mt-0.5 text-vg-ink-700">
                  {region === "Country" && selectedCountryRecord
                    ? `${selectedCountryRecord.country_name} (${selectedCountryRecord.iso3}) has an official SDG 12 Resource Efficiency score of ${(selectedCountryRecord.axis2_resource_efficiency_score ?? 0).toFixed(1)}/100 (${selectedCountryRecord.verigreen_quadrant}), below the ${minGreenScore}/100 policy cutoff. VeriGreen deploys $0 rather than allocating concessional capital to ineligible markets.`
                    : `No verified sovereigns in ${region} meet the ${minGreenScore}/100 threshold. Lower the SDG 12 threshold to evaluate eligible green credit deployment.`}
                </p>
              </div>
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-700 bg-white p-4">
              <p className="text-xs text-vg-ink-600">Projected MSMEs Banked</p>
              <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
                {result.msmes_banked_projected.toLocaleString()}
              </p>
            </div>
            <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-amber-500 bg-white p-4">
              <p className="text-xs text-vg-ink-600">Capital Shifted to Underserved Alpha</p>
              <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
                ${(result.capital_shifted_to_alpha_usd / 1_000_000).toFixed(2)}M
              </p>
            </div>
            <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-500 bg-white p-4">
              <p className="text-xs text-vg-ink-600">Annual CO2e Avoided (Ember Grid Anchored)</p>
              <p className="mt-1 font-mono text-2xl font-bold text-vg-forest-950 tabular-nums-strict">
                {result.co2e_tonnes_avoided_annual.toLocaleString()} tCO2e
              </p>
            </div>
            <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-700 bg-white p-4">
              <p className="text-xs text-vg-ink-600">
                Material Intensity Drop &amp; Borrower Savings
              </p>
              <p className="mt-1 font-mono text-xl font-bold text-vg-forest-950 tabular-nums-strict">
                -{result.material_intensity_reduction_pct.toFixed(1)}% | $
                {result.estimated_borrower_interest_saved_usd.toLocaleString()}
              </p>
            </div>
          </div>

          <div className="rounded-lg border border-vg-border-200 bg-white p-4">
            <h2 className="font-display text-sm font-bold text-vg-forest-950">
              Capital Mobilization vs. Underserved Green Alpha Allocation ($M)
            </h2>
            <div className="mt-3 h-52 w-full">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={180}>
                <BarChart data={capitalChart}>
                  <CartesianGrid stroke={VERIGREEN_CHART_PALETTE.border200} strokeDasharray="3 3" />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: VERIGREEN_CHART_PALETTE.ink900 }}
                  />
                  <YAxis tick={{ fontSize: 11, fill: VERIGREEN_CHART_PALETTE.ink600 }} />
                  <Tooltip />
                  <Bar
                    dataKey="amount_m"
                    fill={VERIGREEN_CHART_PALETTE.emerald700}
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 font-mono text-xs text-vg-ink-600 tabular-nums-strict">
              Eligible markets: {result.eligible_markets_count} | Underserved Alpha:{" "}
              {result.underserved_alpha_markets_count} | Reference Ember grid:{" "}
              {result.weighted_ember_gco2_per_kwh} gCO2/kWh
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
