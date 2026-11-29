"use client";

import { getReplayTrace, simulateAuditTamper, verifyAuditChain } from "@/lib/api";
import { FALLBACK_REPLAY_TRACES } from "@/lib/fixtures";
import type {
  AuditVerifyResponse,
  ReplayTraceResponse,
  SimulateTamperResponse,
} from "@/lib/schemas";
import { AlertTriangle, CheckCircle2, Download, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";

const DEFAULT_REPLAY_ID = "lagos-coldchain-approved";

export default function TracePage() {
  const [trace, setTrace] = useState<ReplayTraceResponse | null>(
    FALLBACK_REPLAY_TRACES[DEFAULT_REPLAY_ID] ?? null,
  );
  const [audit, setAudit] = useState<AuditVerifyResponse | null>(null);
  const [auditOffline, setAuditOffline] = useState<boolean>(true);
  const [tamper, setTamper] = useState<SimulateTamperResponse | null>(null);

  useEffect(() => {
    void getReplayTrace(DEFAULT_REPLAY_ID).then((res) => setTrace(res.data));
    void verifyAuditChain().then((res) => {
      setAudit(res.data);
      setAuditOffline(res.offline);
    });
  }, []);

  async function handleVerify() {
    const res = await verifyAuditChain();
    setAudit(res.data);
    setAuditOffline(res.offline);
  }

  async function handleSimulateTamper() {
    const res = await simulateAuditTamper(2);
    setTamper(res.data);
  }

  function downloadReceipt() {
    const receipt = {
      platform: "VeriGreen Cryptographic REA Audit Receipt",
      author: "Gabriel Okundaye, David Somenu, Nurudeen Akosile",
      offline_replay_mode: auditOffline,
      audit_status: audit,
      tamper_simulation: tamper,
      trace_evidence_ids: trace?.evidence_call_ids ?? [],
    };
    const blob = new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "verigreen_rea_verification_receipt.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-xs font-semibold text-vg-emerald-700 uppercase">
            Append-Only SHA-256 REA Ledger &amp; Tamper Detector
          </p>
          <h1 className="font-display text-2xl font-bold text-vg-forest-950">
            Cryptographic Lineage &amp; Simulate Rogue Tamper
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void handleVerify()}
            className="inline-flex items-center gap-1.5 rounded bg-vg-emerald-700 px-3 py-2 text-xs font-semibold text-white hover:bg-vg-forest-900"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>Verify Hash Chain</span>
          </button>
          <button
            type="button"
            onClick={() => void handleSimulateTamper()}
            className="inline-flex items-center gap-1.5 rounded border border-vg-danger-600 bg-white px-3 py-2 text-xs font-semibold text-vg-danger-600 hover:bg-vg-amber-100"
          >
            <AlertTriangle className="h-4 w-4" />
            <span>Simulate Rogue DB Tamper</span>
          </button>
          <button
            type="button"
            onClick={downloadReceipt}
            className="inline-flex items-center gap-1.5 rounded border border-vg-border-200 bg-white px-3 py-2 text-xs font-semibold text-vg-ink-900 hover:border-vg-emerald-700"
          >
            <Download className="h-4 w-4" />
            <span>Receipt JSON</span>
          </button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {audit ? (
          <div className="rounded-lg border border-vg-border-200 border-l-4 border-l-vg-emerald-700 bg-white p-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-vg-emerald-700" />
              <h2 className="text-sm font-bold text-vg-forest-950">
                {auditOffline
                  ? "Offline Replay Chain Verification"
                  : "Live PostgreSQL Chain Status"}
              </h2>
            </div>
            <p className="mt-2 font-mono text-xs text-vg-ink-900 tabular-nums-strict">
              valid={String(audit.valid)} | checked_count={audit.checked_count}
            </p>
            <p className="mt-1 text-xs text-vg-ink-600">{audit.reason}</p>
          </div>
        ) : null}

        {tamper ? (
          <div className="rounded-lg border border-vg-danger-600/40 border-l-4 border-l-vg-danger-600 bg-white p-4">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-vg-danger-600" />
              <h2 className="text-sm font-bold text-vg-forest-950">
                Sandboxed Tamper Drill Result
              </h2>
            </div>
            <p className="mt-2 font-mono text-xs text-vg-danger-600 tabular-nums-strict">
              chain_valid={String(tamper.chain_valid)} | corrupted_event_id=
              {String(tamper.corrupted_event_id ?? "none")} | live_ledger_intact=
              {String(tamper.live_ledger_intact)}
            </p>
            <p className="mt-1 text-xs text-vg-ink-600">{tamper.reason}</p>
          </div>
        ) : null}
      </div>

      {trace ? (
        <section className="rounded-lg border border-vg-border-200 bg-white p-5">
          <h2 className="font-display text-base font-bold text-vg-forest-950">
            Canonical SHA-256 REA Event Chain ({trace.title})
          </h2>
          <div className="mt-3 space-y-2">
            {trace.rea_chain.map((ev, idx) => (
              <div
                key={`${ev.event_id}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-vg-border-200 bg-vg-surface-50 px-3 py-2 font-mono text-xs tabular-nums-strict"
              >
                <span className="font-bold text-vg-emerald-700">
                  #{ev.event_id} {ev.event_type}
                </span>
                <span className="break-all text-[11px] text-vg-ink-600">
                  sha256: {ev.record_hash}
                </span>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
