"use client";

import { runPolicySimulation } from "@/lib/api";
import { FALLBACK_SIMULATION } from "@/lib/fixtures";
import type { SimulateResponse } from "@/lib/schemas";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function SimulatorPage() {
  const [region, setRegion] = useState<"Africa" | "Global" | "Country">("Africa");
  const [countryIso3, setCountryIso3] = useState<string>("KEN");
  const [poolMillions, setPoolMillions] = useState<number>(25);
  const [subsidyBps, setSubsidyBps] = useState<number>(250);
  const [minGreenScore, setMinGreenScore] = useState<number>(55);
  const [avgLoanUsd, setAvgLoanUsd] = useState<number>(2500);
  const [result, setResult] = useState<SimulateResponse>(FALLBACK_SIMULATION);
  const [offline, setOffline] = useState<boolean>(true);

  useEffect(() => {
    void runPolicySimulation({
      region,
      country_iso3: region === "Country" ? countryIso3 : null,
      concessional_pool_usd_millions: poolMillions,
      green_rate_subsidy_bps: subsidyBps,
      min_green_score_threshold: minGreenScore,
      avg_msme_loan_usd: avgLoanUsd,
    }).then((res) => {
      setResult(res.data);
      setOffline(res.offline);
    });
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
        <span className="rounded border border-vg-border-200 bg-white px-3 py-1 font-mono text-xs text-vg-ink-600">
          {offline ? "Local Deterministic Model" : "Live FastAPI Z3/SSOT Engine"}
        </span>
      </div>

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
              <span className="font-semibold text-vg-ink-600">ISO-3 Country</span>
              <select
                value={countryIso3}
                onChange={(e) => setCountryIso3(e.target.value)}
                className="mt-1 w-full rounded border border-vg-border-200 px-3 py-2 font-mono text-xs text-vg-ink-900"
              >
                <option value="KEN">KEN (Kenya)</option>
                <option value="NGA">NGA (Nigeria)</option>
                <option value="UGA">UGA (Uganda)</option>
                <option value="ETH">ETH (Ethiopia)</option>
                <option value="ZAF">ZAF (South Africa)</option>
                <option value="BRA">BRA (Brazil)</option>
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
        </section>

        <section className="space-y-5 lg:col-span-7">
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
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={capitalChart}>
                  <CartesianGrid stroke="#D3E3DB" strokeDasharray="3 3" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#11221B" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#4A6157" }} />
                  <Tooltip />
                  <Bar dataKey="amount_m" fill="#0D7A4E" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 font-mono text-xs text-vg-ink-600 tabular-nums-strict">
              Eligible markets: {result.eligible_markets_count} | Underserved Alpha:{" "}
              {result.underserved_alpha_markets_count} | Weighted grid:{" "}
              {result.weighted_ember_gco2_per_kwh} gCO2/kWh
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
