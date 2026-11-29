"use client";

import { useRuntimeStatus } from "@/components/RuntimeStatusProvider";
import {
  ApiHttpError,
  getReplayTrace,
  listAuditEvents,
  simulateAuditTamper,
  verifyAuditChain,
} from "@/lib/api";
import { FALLBACK_REPLAY_SUMMARIES, FALLBACK_REPLAY_TRACES } from "@/lib/fixtures";
import type {
  AuditVerifyResponse,
  ReaChainEvent,
  ReplayTraceResponse,
  SimulateTamperResponse,
} from "@/lib/schemas";
import { AlertTriangle, CheckCircle2, Download, ShieldCheck } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

const DEFAULT_REPLAY_ID = "lagos-coldchain-approved";

function TracePageContent() {
  const searchParams = useSearchParams();
  const appIdFilter = searchParams.get("application_id") ?? undefined;
  const { apiStatus } = useRuntimeStatus();

  const [selectedReplayId, setSelectedReplayId] = useState<string>(DEFAULT_REPLAY_ID);
  const [trace, setTrace] = useState<ReplayTraceResponse | null>(
    FALLBACK_REPLAY_TRACES[DEFAULT_REPLAY_ID] ?? null,
  );
  const [liveEvents, setLiveEvents] = useState<ReaChainEvent[]>([]);
  const [audit, setAudit] = useState<AuditVerifyResponse | null>(null);
  const [auditOffline, setAuditOffline] = useState<boolean>(true);
  const [tamper, setTamper] = useState<SimulateTamperResponse | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const loadAuditState = useCallback(async () => {
    try {
      const [eventsRes, verifyRes] = await Promise.all([
        listAuditEvents(appIdFilter),
        verifyAuditChain(appIdFilter),
      ]);
      setLiveEvents(eventsRes.data);
      setAudit(verifyRes.data);
      setAuditOffline(verifyRes.offline);
    } catch (err) {
      setErrorBanner(
        err instanceof ApiHttpError ? err.message : "Failed to verify REA hash chain.",
      );
    }
  }, [appIdFilter]);

  useEffect(() => {
    void getReplayTrace(selectedReplayId)
      .then((res) => setTrace(res.data))
      .catch(() => setTrace(FALLBACK_REPLAY_TRACES[selectedReplayId] ?? null));
  }, [selectedReplayId]);

  useEffect(() => {
    void loadAuditState();
  }, [loadAuditState]);

  async function handleVerify() {
    setBusy(true);
    setErrorBanner(null);
    try {
      await loadAuditState();
    } finally {
      setBusy(false);
    }
  }

  async function handleSimulateTamper() {
    setBusy(true);
    setErrorBanner(null);
    try {
      const targetId = liveEvents.length > 0 ? (liveEvents[0]?.event_id ?? null) : null;
      const res = await simulateAuditTamper(targetId);
      setTamper(res.data);
    } catch (err) {
      setErrorBanner(
        err instanceof ApiHttpError ? err.message : "Failed to run sandboxed tamper drill.",
      );
    } finally {
      setBusy(false);
    }
  }

  function downloadReceipt() {
    const receipt = {
      platform: "VeriGreen Cryptographic REA Audit Receipt",
      author: "Gabriel Okundaye, David Somenu, Nurudeen Akosile",
      offline_replay_mode: auditOffline,
      storage_mode: auditOffline ? "offline_replay" : (apiStatus?.storage_mode ?? "in_memory"),
      application_id_filter: appIdFilter ?? null,
      audit_status: audit,
      tamper_simulation: tamper,
      live_event_count: liveEvents.length,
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

  const ledgerStatusHeading = auditOffline
    ? "Offline Replay Chain Verification"
    : apiStatus?.storage_mode === "postgres"
      ? "Live PostgreSQL REA Chain Status"
      : "Live FastAPI In-Memory REA Chain Status";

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
            disabled={busy}
            onClick={() => void handleVerify()}
            className="inline-flex items-center gap-1.5 rounded bg-vg-emerald-700 px-3 py-2 text-xs font-semibold text-white hover:bg-vg-forest-900 disabled:opacity-50"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>Verify Hash Chain</span>
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleSimulateTamper()}
            className="inline-flex items-center gap-1.5 rounded border border-vg-danger-600 bg-white px-3 py-2 text-xs font-semibold text-vg-danger-600 hover:bg-vg-amber-100 disabled:opacity-50"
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

      {errorBanner ? (
        <div className="rounded border border-vg-danger-600/40 bg-vg-amber-100 px-3 py-2 text-xs text-vg-danger-600">
          {errorBanner}
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        {audit ? (
          <div
            className={`rounded-lg border border-l-4 bg-white p-4 ${
              audit.valid
                ? "border-vg-border-200 border-l-vg-emerald-700"
                : "border-vg-danger-600/40 border-l-vg-danger-600"
            }`}
          >
            <div className="flex items-center gap-2">
              {audit.valid ? (
                <CheckCircle2 className="h-4 w-4 text-vg-emerald-700" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-vg-danger-600" />
              )}
              <h2 className="text-sm font-bold text-vg-forest-950">{ledgerStatusHeading}</h2>
            </div>
            <p
              className={`mt-2 font-mono text-xs tabular-nums-strict ${
                audit.valid ? "text-vg-ink-900" : "text-vg-danger-600"
              }`}
            >
              valid={String(audit.valid)} | checked_count={audit.checked_count}
              {appIdFilter ? ` | app=${appIdFilter}` : ""}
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
              tampered={String(tamper.tampered)} | chain_valid={String(tamper.chain_valid)} |
              corrupted_event_id={String(tamper.corrupted_event_id ?? "none")} | live_ledger_intact=
              {String(tamper.live_ledger_intact)}
            </p>
            <p className="mt-1 text-xs text-vg-ink-600">{tamper.reason}</p>
          </div>
        ) : null}
      </div>

      {liveEvents.length > 0 ? (
        <section className="rounded-lg border border-vg-border-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-base font-bold text-vg-forest-950">
              Live Session REA Event Chain ({liveEvents.length} Events)
            </h2>
            <span className="rounded border border-vg-emerald-700/30 bg-vg-surface-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-vg-emerald-700">
              Live Append-Only Ledger
            </span>
          </div>
          <div className="mt-3 space-y-2">
            {liveEvents.map((ev) => (
              <div
                key={`live-${ev.event_id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-vg-border-200 bg-vg-surface-50 px-3 py-2 font-mono text-xs tabular-nums-strict"
              >
                <span className="font-bold text-vg-emerald-700">
                  #{ev.event_id} {ev.event_type} ({ev.execution_id})
                </span>
                <span className="break-all text-[11px] text-vg-ink-600">
                  sha256: {ev.record_hash}
                </span>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {trace ? (
        <section className="rounded-lg border border-vg-border-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-base font-bold text-vg-forest-950">
              Signed Reference Replay Chain ({trace.title})
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {FALLBACK_REPLAY_SUMMARIES.map((item) => (
                <button
                  key={item.replay_id}
                  type="button"
                  onClick={() => setSelectedReplayId(item.replay_id)}
                  className={`rounded border px-2 py-1 font-mono text-[11px] font-semibold ${
                    selectedReplayId === item.replay_id
                      ? "border-vg-forest-950 bg-vg-forest-950 text-white"
                      : "border-vg-border-200 bg-vg-surface-50 text-vg-ink-600 hover:border-vg-emerald-700"
                  }`}
                >
                  {item.country_iso3}
                </button>
              ))}
            </div>
          </div>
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

export default function TracePage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-lg border border-vg-border-200 bg-white p-6 text-xs text-vg-ink-600">
          Loading cryptographic REA chain...
        </div>
      }
    >
      <TracePageContent />
    </Suspense>
  );
}
