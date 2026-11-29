"use client";

import { askCertifiedOntologyStream, listOntologyKPIs } from "@/lib/api";
import { FALLBACK_ONTOLOGY_ANSWER, FALLBACK_ONTOLOGY_KPIS } from "@/lib/fixtures";
import type { OntologyAskResponse, OntologyKPIItem } from "@/lib/schemas";
import { Database, Lock, Send } from "lucide-react";
import { useEffect, useState } from "react";

const QUICK_PROMPTS = [
  "Show top 10 verified Underserved Green Alpha African sovereigns",
  "Summarize global verified quadrant distribution across sovereigns",
  "Audit quarantined incomplete or outlier sovereign counts by MECE bucket",
  "Show corporate SDG 12 alignment rate and Altman Z-score by sector",
  "Summarize immutable REA ledger events across event types",
  "Rank African sovereigns with cleanest grid Ember gCO2 per kWh and UNEP DMC intensity",
  "Report hourly smart-meter kWh readings from individual factories (Unanswerable Trap)",
] as const;

export default function OntologyPage() {
  const [question, setQuestion] = useState<string>(QUICK_PROMPTS[0]);
  const [kpis, setKpis] = useState<OntologyKPIItem[]>(FALLBACK_ONTOLOGY_KPIS);
  const [stage, setStage] = useState<string>("ready");
  const [answer, setAnswer] = useState<OntologyAskResponse>(FALLBACK_ONTOLOGY_ANSWER);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    void listOntologyKPIs().then((res) => setKpis(res.data));
  }, []);

  async function handleAsk(queryText: string) {
    setQuestion(queryText);
    setLoading(true);
    setStage("check_readiness");
    try {
      const res = await askCertifiedOntologyStream(queryText, (evtStage) => setStage(evtStage));
      setAnswer(res.data);
      setStage("completed");
    } finally {
      setLoading(false);
    }
  }

  const columns = answer.rows.length > 0 && answer.rows[0] ? Object.keys(answer.rows[0]) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-mono text-xs font-semibold text-vg-emerald-700 uppercase">
            NVIDIA Auto Ontology Certified Semantic Layer
          </p>
          <h1 className="font-display text-2xl font-bold text-vg-forest-950">
            Ask the Certified Ledger (Read-Only Role)
          </h1>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded border border-vg-border-200 bg-white px-3 py-1 font-mono text-xs text-vg-ink-600">
          <Lock className="h-3.5 w-3.5 text-vg-emerald-700" />
          <span>verigreen_ontology_ro | stage: {stage}</span>
        </span>
      </div>

      <section className="rounded-lg border border-vg-border-200 bg-white p-5">
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about African Underserved Green Alpha, quarantine counts, REA events..."
            className="min-w-64 flex-1 rounded-md border border-vg-border-200 px-3 py-2 text-sm text-vg-ink-900"
          />
          <button
            type="button"
            onClick={() => void handleAsk(question)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md bg-vg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-vg-forest-900 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            <span>{loading ? "Querying SQL..." : "Run Certified SQL"}</span>
          </button>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => void handleAsk(q)}
              className="rounded border border-vg-border-200 bg-vg-surface-50 px-2.5 py-1 text-left text-[11px] font-medium text-vg-ink-900 hover:border-vg-emerald-700"
            >
              {q}
            </button>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-vg-border-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span
            className={`rounded px-2 py-0.5 font-mono text-xs font-bold ${
              answer.status === "ANSWERED"
                ? "bg-vg-emerald-700 text-white"
                : "bg-vg-danger-600 text-white"
            }`}
          >
            {answer.status} | {answer.certified_kpi_id}
          </span>
          <span className="font-mono text-[11px] text-vg-ink-600 tabular-nums-strict">
            SHA-256: {answer.result_sha256.slice(0, 20)}... | mode: {answer.source_mode}
          </span>
        </div>

        <p className="mt-3 text-sm font-medium text-vg-ink-900">{answer.answer_summary}</p>

        {answer.sql_query ? (
          <pre className="mt-3 overflow-x-auto rounded border border-vg-border-200 bg-vg-forest-950 p-3 font-mono text-xs text-vg-emerald-500">
            {answer.sql_query}
          </pre>
        ) : null}

        {columns.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-vg-border-200 bg-vg-surface-50">
                  {columns.map((col) => (
                    <th key={col} className="px-3 py-2 font-mono font-semibold text-vg-ink-600">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {answer.rows.map((row) => {
                  const rowKey = JSON.stringify(row);
                  return (
                    <tr key={rowKey} className="border-b border-vg-border-200">
                      {columns.map((col) => (
                        <td
                          key={col}
                          className="px-3 py-2 font-mono text-vg-ink-900 tabular-nums-strict"
                        >
                          {String(row[col] ?? "")}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <section className="rounded-lg border border-vg-border-200 bg-white p-5">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-vg-emerald-700" />
          <h2 className="font-display text-sm font-bold text-vg-forest-950">
            6 Certified SqlAttribute KPIs (docs/ontology/verigreen_ossie.yaml)
          </h2>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {kpis.map((item) => (
            <div
              key={item.kpi_id}
              className="rounded border border-vg-border-200 bg-vg-surface-50 p-3 text-xs"
            >
              <p className="font-mono text-[11px] font-bold text-vg-emerald-700">{item.kpi_id}</p>
              <p className="mt-1 font-semibold text-vg-ink-900">{item.name}</p>
              <p className="mt-1 text-[11px] text-vg-ink-600">{item.grain_note}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
