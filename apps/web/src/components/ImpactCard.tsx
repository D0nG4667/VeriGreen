"use client";

import { useLocaleCurrency } from "@/components/LocaleCurrencyProvider";
import { formatDisplayMoney, fxDisclosureText } from "@/lib/i18n";
import {
  type ImpactCardData,
  downloadBlob,
  impactCardAuditJson,
  renderImpactCardPng,
  renderQrDataUrl,
  shareImpactCard,
} from "@/lib/impact-card";
import { Download, FileJson, Share2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

interface ImpactCardProps {
  data: ImpactCardData;
}

function usd(value: number): string {
  return value.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

/** Locked-in proof and shareable impact card (Figma frame 1:1208) with a verification QR. */
export function ImpactCard({ data }: ImpactCardProps) {
  const { currency } = useLocaleCurrency();
  const isLocal = currency !== "USD";
  const fxNote = fxDisclosureText(currency);
  const money = (amountUsd: number) =>
    isLocal ? formatDisplayMoney(amountUsd, currency) : usd(amountUsd);
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void renderQrDataUrl(data.qrPayload)
      .then((url) => {
        if (!cancelled) setQrDataUrl(url);
      })
      .catch(() => {
        if (!cancelled) setQrDataUrl(null);
      });
    return () => {
      cancelled = true;
    };
  }, [data.qrPayload]);

  async function handleShare() {
    setBusy(true);
    setNotice(null);
    try {
      const outcome = await shareImpactCard(data);
      setNotice(
        outcome === "downloaded"
          ? "Sharing is not available here, so the card image was downloaded."
          : outcome === "cancelled"
            ? null
            : "Impact card shared.",
      );
    } catch {
      setNotice("We could not create the card image. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePng() {
    setBusy(true);
    setNotice(null);
    try {
      downloadBlob(await renderImpactCardPng(data), `verigreen_impact_${data.applicationId}.png`);
    } catch {
      setNotice("We could not create the card image. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function handleJson() {
    const blob = new Blob([impactCardAuditJson(data)], { type: "application/json" });
    downloadBlob(blob, `verigreen_impact_${data.applicationId}.json`);
  }

  return (
    <section aria-labelledby="impact-card-heading" className="space-y-3">
      <h3 id="impact-card-heading" className="font-display text-xl font-bold text-vg-forest-950">
        Offer accepted. Your proof is locked in.
      </h3>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-vg-border-200 bg-white px-4 py-3">
          <p className="text-xs text-vg-ink-700">CO2e avoided per year (estimate)</p>
          <p className="font-display text-3xl font-bold text-vg-emerald-700 tabular-nums-strict">
            {data.tco2eAvoidedAnnual.toFixed(2)} t
          </p>
          <p className="mt-1 text-[11px] text-vg-ink-600">{data.impactMethodNote}</p>
        </div>
        <div className="rounded-xl border border-vg-border-200 bg-white px-4 py-3">
          <p className="text-xs text-vg-ink-700">New offer</p>
          <p className="font-display text-3xl font-bold text-vg-forest-950 tabular-nums-strict">
            {data.principalUsd != null ? money(data.principalUsd) : "Pending"}
          </p>
          {data.interestSavedUsd != null ? (
            <p className="mt-1 text-[11px] text-vg-ink-600">
              {money(data.interestSavedUsd)} interest saved over the term
              {isLocal && data.principalUsd != null ? ` (${usd(data.principalUsd)} USD)` : ""}
            </p>
          ) : null}
          {fxNote ? <p className="mt-0.5 text-[10px] text-vg-ink-600">{fxNote}</p> : null}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-vg-border-200 bg-white px-4 py-3">
        {qrDataUrl ? (
          <img
            src={qrDataUrl}
            alt={
              data.verifyUrl
                ? "QR code linking to this proof in the bank audit trail"
                : "QR code holding the offline proof fingerprint"
            }
            width={112}
            height={112}
            className="rounded-md border border-vg-border-200"
          />
        ) : null}
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap gap-1.5">
            <span className="rounded-full border border-vg-emerald-700/30 bg-vg-surface-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-vg-forest-950">
              Z3: {data.z3Status}
            </span>
            <span className="rounded-full border border-vg-forest-900/30 bg-vg-surface-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-vg-forest-950">
              {data.dataSource === "live_proof"
                ? "Ledger block committed"
                : "Offline record (not on bank ledger)"}
            </span>
          </div>
          <p className="text-[11px] text-vg-ink-700">
            {data.verifyUrl
              ? "Visible to your bank in the Command Center trace. Scan the QR to verify."
              : "Created offline. Reconnect and re-run the check to place it on the bank ledger."}
          </p>
          {data.recordHash ? (
            <p className="break-all font-mono text-[10px] text-vg-ink-600">
              Record {data.recordHash}
            </p>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => void handleShare()}
          disabled={busy}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-vg-forest-950 px-4 py-2.5 text-sm font-bold text-white hover:bg-vg-forest-900 disabled:opacity-50"
        >
          <Share2 className="h-4 w-4" aria-hidden="true" />
          <span>Share impact card</span>
        </button>
        <button
          type="button"
          onClick={() => void handlePng()}
          disabled={busy}
          className="inline-flex items-center gap-1.5 rounded-xl border border-vg-border-200 bg-white px-3 py-2.5 text-xs font-semibold text-vg-forest-950 hover:border-vg-emerald-700 disabled:opacity-50"
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          <span>Card image</span>
        </button>
        <button
          type="button"
          onClick={handleJson}
          className="inline-flex items-center gap-1.5 rounded-xl border border-vg-border-200 bg-white px-3 py-2.5 text-xs font-semibold text-vg-forest-950 hover:border-vg-emerald-700"
        >
          <FileJson className="h-4 w-4" aria-hidden="true" />
          <span>Auditor JSON</span>
        </button>
        {data.verifyUrl ? (
          <Link
            href={`/trace?application_id=${encodeURIComponent(data.applicationId)}`}
            className="inline-flex items-center rounded-xl border border-vg-emerald-700 bg-white px-3 py-2.5 text-xs font-semibold text-vg-emerald-700 hover:bg-vg-surface-50"
          >
            View in Bank Trace
          </Link>
        ) : null}
      </div>
      {notice ? <output className="block text-[11px] text-vg-ink-700">{notice}</output> : null}
    </section>
  );
}
