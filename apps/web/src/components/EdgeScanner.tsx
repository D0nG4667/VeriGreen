"use client";

import { submitConsentDecision, submitUnderwriting } from "@/lib/api";
import type { OpenApiUnderwriteRequest, UnderwriteResponse } from "@/lib/schemas";
import { CheckCircle2, Download, FileWarning, Mic, ShieldAlert, Upload } from "lucide-react";
import { type ChangeEvent, useState } from "react";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  0?: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results?: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionInstanceLike {
  lang: string;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
}

type SpeechCtor = new () => SpeechRecognitionInstanceLike;

interface SampleBill {
  id: string;
  label: string;
  subtitle: string;
  payload: OpenApiUnderwriteRequest;
}

const SAMPLE_BILLS: readonly SampleBill[] = [
  {
    id: "lagos_solar",
    label: "Lagos Cold-Chain Solar",
    subtitle: "NGA | $1,500 loan | 75% solar verified",
    payload: {
      country_iso3: "NGA",
      industry_isic: "C10_AGRO_COLDCHAIN",
      loan_tier: "micro",
      requested_loan_usd: 1500,
      monthly_verified_revenue_usd: 2400,
      existing_monthly_debt_usd: 120,
      energy_spend_usd: 180,
      claimed_solar_share_pct: 75,
      diesel_receipts_usd: 20,
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: `lagos_demo_${Date.now()}`,
      ocr_text: "IKEDP Solar Microgrid Statement 1000 kWh verified.",
    },
  },
  {
    id: "nairobi_kiosk",
    label: "Nairobi Solar Micro-Kiosk",
    subtitle: "KEN | $1,200 loan | 90% clean grid",
    payload: {
      country_iso3: "KEN",
      industry_isic: "G47_SOLAR_KIOSK",
      loan_tier: "micro",
      requested_loan_usd: 1200,
      monthly_verified_revenue_usd: 2200,
      existing_monthly_debt_usd: 90,
      energy_spend_usd: 130,
      claimed_solar_share_pct: 90,
      diesel_receipts_usd: 10,
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: `nairobi_demo_${Date.now()}`,
      ocr_text: "Kenya Power Clean Solar Inverter Receipt 720 kWh.",
    },
  },
  {
    id: "forged_diesel",
    label: "Forged Diesel Spoof",
    subtitle: "GHA | Traps SK_REPLAY + SK_PHYSICAL",
    payload: {
      country_iso3: "GHA",
      industry_isic: "G47_RETAIL",
      loan_tier: "micro",
      requested_loan_usd: 1800,
      monthly_verified_revenue_usd: 2000,
      existing_monthly_debt_usd: 150,
      energy_spend_usd: 210,
      claimed_solar_share_pct: 92,
      diesel_receipts_usd: 195,
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: "DUPLICATE_FORGED_DIESEL_01",
      ocr_text: "ECG Bill Duplicate hash + heavy diesel purchase.",
    },
  },
];

interface EdgeScannerProps {
  onResult: (result: UnderwriteResponse) => void;
}

export function EdgeScanner({ onResult }: EdgeScannerProps) {
  const [selectedId, setSelectedId] = useState<string>("lagos_solar");
  const [loanUsd, setLoanUsd] = useState<number>(1500);
  const [revenueUsd, setRevenueUsd] = useState<number>(2400);
  const [solarPct, setSolarPct] = useState<number>(75);
  const [energyUsd, setEnergyUsd] = useState<number>(180);
  const [voiceNote, setVoiceNote] = useState<string>("");
  const [listening, setListening] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [outcome, setOutcome] = useState<UnderwriteResponse | null>(null);
  const [offlineMode, setOfflineMode] = useState<boolean>(false);

  async function runScan(overridePayload?: OpenApiUnderwriteRequest) {
    setSubmitting(true);
    try {
      const base = SAMPLE_BILLS.find((b) => b.id === selectedId)?.payload;
      const reqPayload: OpenApiUnderwriteRequest = overridePayload ?? {
        country_iso3: base?.country_iso3 ?? "NGA",
        industry_isic: base?.industry_isic ?? "C10_AGRO_COLDCHAIN",
        loan_tier: "micro",
        requested_loan_usd: loanUsd,
        monthly_verified_revenue_usd: revenueUsd,
        existing_monthly_debt_usd: base?.existing_monthly_debt_usd ?? 120,
        energy_spend_usd: energyUsd,
        claimed_solar_share_pct: solarPct,
        diesel_receipts_usd: base?.diesel_receipts_usd ?? 20,
        submitted_artifacts: ["utility_bill", "cashflow_3m"],
        proof_phash:
          selectedId === "forged_diesel"
            ? "DUPLICATE_FORGED_DIESEL_01"
            : `edge_${selectedId}_${Math.round(loanUsd)}_${Date.now()}`,
        ocr_text: voiceNote
          ? `Trader voice query: ${voiceNote}`
          : (base?.ocr_text ?? "Utility statement verified."),
      };
      const res = await submitUnderwriting(reqPayload);
      setOutcome(res.data);
      setOfflineMode(res.offline);
      onResult(res.data);
    } finally {
      setSubmitting(false);
    }
  }

  function applySample(bill: SampleBill) {
    setSelectedId(bill.id);
    setLoanUsd(bill.payload.requested_loan_usd);
    setRevenueUsd(bill.payload.monthly_verified_revenue_usd);
    setSolarPct(bill.payload.claimed_solar_share_pct ?? 75);
    setEnergyUsd(bill.payload.energy_spend_usd ?? 180);
    void runScan({
      ...bill.payload,
      proof_phash:
        bill.id === "forged_diesel"
          ? "DUPLICATE_FORGED_DIESEL_01"
          : `sample_${bill.id}_${Date.now()}`,
    });
  }

  function handleVoiceQuery() {
    const win = window as unknown as {
      SpeechRecognition?: SpeechCtor;
      webkitSpeechRecognition?: SpeechCtor;
    };
    const Recognition = win.SpeechRecognition ?? win.webkitSpeechRecognition;
    if (!Recognition) {
      const sampleTranscript =
        "Check $1,200 solar working-capital eligibility for Kenya cold-chain kiosk at 85% solar.";
      setVoiceNote(sampleTranscript);
      setSelectedId("nairobi_kiosk");
      setLoanUsd(1200);
      setRevenueUsd(2200);
      setSolarPct(85);
      setEnergyUsd(130);
      void runScan({
        country_iso3: "KEN",
        industry_isic: "G47_SOLAR_KIOSK",
        loan_tier: "micro",
        requested_loan_usd: 1200,
        monthly_verified_revenue_usd: 2200,
        energy_spend_usd: 130,
        claimed_solar_share_pct: 85,
        submitted_artifacts: ["utility_bill", "cashflow_3m"],
        proof_phash: `voice_fallback_${Date.now()}`,
        ocr_text: sampleTranscript,
      });
      return;
    }

    const rec = new Recognition();
    rec.lang = "en-US";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (evt) => {
      const transcript = evt.results?.[0]?.[0]?.transcript ?? "";
      if (transcript) {
        setVoiceNote(transcript);
        void runScan({
          country_iso3: "NGA",
          loan_tier: "micro",
          requested_loan_usd: loanUsd,
          monthly_verified_revenue_usd: revenueUsd,
          energy_spend_usd: energyUsd,
          claimed_solar_share_pct: solarPct,
          submitted_artifacts: ["utility_bill", "cashflow_3m"],
          proof_phash: `voice_live_${Date.now()}`,
          ocr_text: `Spoken trader query: ${transcript}`,
        });
      }
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  }

  function handleAudioUpload(evt: ChangeEvent<HTMLInputElement>) {
    const file = evt.target.files?.[0];
    if (!file) return;
    const label = `Audio voice note uploaded (${file.name}, ${(file.size / 1024).toFixed(1)} KB)`;
    setVoiceNote(label);
    void runScan({
      country_iso3: "NGA",
      loan_tier: "micro",
      requested_loan_usd: loanUsd,
      monthly_verified_revenue_usd: revenueUsd,
      energy_spend_usd: energyUsd,
      claimed_solar_share_pct: solarPct,
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: `audio_upload_${Date.now()}`,
      ocr_text: label,
    });
  }

  async function handleConsent(approved: boolean) {
    if (!outcome) return;
    setSubmitting(true);
    try {
      const updated = await submitConsentDecision(outcome.application_id, approved);
      setOutcome(updated);
      onResult(updated);
    } finally {
      setSubmitting(false);
    }
  }

  function downloadImpactCard() {
    if (!outcome) return;
    const z3 = outcome.z3_result as { green_rate_discount_bps?: number; z3_status?: string };
    const ml = outcome.ml_scoring as { green_score?: number; access_prob?: number };
    const card = {
      platform: "VeriGreen SDG 12 Impact Certificate",
      author: "Gabriel Okundaye",
      application_id: outcome.application_id,
      country_iso3: outcome.country_iso3,
      final_decision: outcome.final_decision,
      green_score: ml.green_score ?? 0,
      access_probability: ml.access_prob ?? 0,
      z3_status: z3.z3_status ?? "SKIPPED",
      green_rate_discount_bps: z3.green_rate_discount_bps ?? 0,
      record_hash: outcome.record_hash ?? null,
      evidence_call_ids: outcome.evidence_call_ids,
    };
    const blob = new Blob([JSON.stringify(card, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `verigreen_sdg12_card_${outcome.application_id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const z3 = (outcome?.z3_result ?? {}) as {
    z3_status?: string;
    green_rate_discount_bps?: number;
    violated_covenants?: string[];
  };
  const ml = (outcome?.ml_scoring ?? {}) as { green_score?: number; access_prob?: number };
  const greenScore = Number(ml.green_score ?? 0);
  const discountBps = Number(z3.green_rate_discount_bps ?? 0);

  return (
    <section className="rounded-lg border border-vg-border-200 bg-white p-5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="font-mono text-[11px] font-semibold tracking-wider text-vg-emerald-700 uppercase">
            Citizen &amp; MSME Edge Scanner
          </p>
          <h2 className="font-display text-lg font-bold text-vg-forest-950">
            Zero-Login Proof &amp; Voice Check
          </h2>
        </div>
        <span className="rounded border border-vg-border-200 bg-vg-surface-50 px-2 py-0.5 font-mono text-[11px] text-vg-ink-600">
          {offlineMode ? "Offline Replay Mode" : "Live FastAPI Edge"}
        </span>
      </div>

      <div className="mt-4">
        <p className="text-xs font-semibold text-vg-ink-600 uppercase">
          1. Tap a Sample Proof Bill
        </p>
        <div className="mt-2 grid gap-2">
          {SAMPLE_BILLS.map((bill) => (
            <button
              key={bill.id}
              type="button"
              onClick={() => applySample(bill)}
              className={`rounded-md border px-3 py-2 text-left transition ${
                selectedId === bill.id
                  ? "border-vg-emerald-700 bg-vg-surface-50"
                  : "border-vg-border-200 bg-white hover:border-vg-emerald-500"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-vg-ink-900">{bill.label}</span>
                <span className="font-mono text-[11px] text-vg-emerald-700">
                  {bill.payload.country_iso3}
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-vg-ink-600">{bill.subtitle}</p>
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2.5">
        <label className="block text-xs">
          <span className="font-medium text-vg-ink-600">Requested Loan ($)</span>
          <input
            type="number"
            min={100}
            max={500000}
            value={loanUsd}
            onChange={(e) => setLoanUsd(Number(e.target.value) || 0)}
            className="mt-1 w-full rounded border border-vg-border-200 px-2.5 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
          />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-vg-ink-600">Monthly Revenue ($)</span>
          <input
            type="number"
            min={100}
            max={5000000}
            value={revenueUsd}
            onChange={(e) => setRevenueUsd(Number(e.target.value) || 0)}
            className="mt-1 w-full rounded border border-vg-border-200 px-2.5 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
          />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-vg-ink-600">Verified Solar (%)</span>
          <input
            type="number"
            min={0}
            max={100}
            value={solarPct}
            onChange={(e) => setSolarPct(Number(e.target.value) || 0)}
            className="mt-1 w-full rounded border border-vg-border-200 px-2.5 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
          />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-vg-ink-600">Energy Spend ($)</span>
          <input
            type="number"
            min={0}
            max={500000}
            value={energyUsd}
            onChange={(e) => setEnergyUsd(Number(e.target.value) || 0)}
            className="mt-1 w-full rounded border border-vg-border-200 px-2.5 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
          />
        </label>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => void runScan()}
          disabled={submitting}
          className="flex-1 rounded-md bg-vg-emerald-700 px-3 py-2 text-xs font-semibold text-white transition hover:bg-vg-forest-900 disabled:opacity-50"
        >
          {submitting ? "Verifying Proofs..." : "Run Proof & Z3 Check"}
        </button>
        <button
          type="button"
          onClick={handleVoiceQuery}
          className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs font-semibold transition ${
            listening
              ? "border-vg-amber-500 bg-vg-amber-100 text-vg-ink-900"
              : "border-vg-border-200 bg-vg-surface-50 text-vg-ink-900 hover:border-vg-emerald-700"
          }`}
        >
          <Mic className="h-3.5 w-3.5 text-vg-emerald-700" />
          <span>{listening ? "Listening..." : "Voice Query"}</span>
        </button>
        <label className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-vg-border-200 bg-white px-2.5 py-2 text-xs font-medium text-vg-ink-600 hover:border-vg-emerald-700">
          <Upload className="h-3.5 w-3.5" />
          <span>Audio</span>
          <input type="file" accept="audio/*" onChange={handleAudioUpload} className="hidden" />
        </label>
      </div>

      {voiceNote ? (
        <p className="mt-2 rounded border border-vg-border-200 bg-vg-amber-100 px-2.5 py-1.5 text-[11px] text-vg-ink-900">
          Voice input: {voiceNote}
        </p>
      ) : null}

      {outcome ? (
        <div
          className={`mt-4 rounded-md border p-3.5 ${
            outcome.final_decision === "REJECTED" || outcome.final_decision === "MISSING_EVIDENCE"
              ? "border-vg-danger-600/40 border-l-4 border-l-vg-danger-600 bg-white"
              : "border-vg-emerald-700/40 border-l-4 border-l-vg-emerald-700 bg-vg-surface-50"
          }`}
        >
          <div className="flex items-start gap-2">
            {outcome.final_decision === "REJECTED" ? (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-vg-danger-600" />
            ) : outcome.final_decision === "MISSING_EVIDENCE" ? (
              <FileWarning className="mt-0.5 h-4 w-4 shrink-0 text-vg-amber-500" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-vg-emerald-700" />
            )}
            <div className="min-w-0 flex-1">
              <p className="text-xs font-bold text-vg-forest-950 tabular-nums-strict">
                {outcome.final_decision === "APPROVED"
                  ? `Approved & Disbursed | Green Score ${greenScore.toFixed(1)}/100 | -$${((loanUsd * discountBps) / 10000).toFixed(0)}/yr (-${discountBps} bps APR)`
                  : outcome.final_decision === "AWAITING_CONSENT"
                    ? `Verified Offer Ready | Green Score ${greenScore.toFixed(1)}/100 | $${loanUsd.toLocaleString()} at -${discountBps} bps APR`
                    : `Blocked (${outcome.final_decision}) | Skeptic: ${outcome.skeptic_verdict} | Z3: ${z3.z3_status ?? "SKIPPED"}`}
              </p>
              <p className="mt-1 text-[11px] text-vg-ink-600">{outcome.analysis_memo}</p>
              {outcome.skeptic_rule_hits.length > 0 ? (
                <p className="mt-1 font-mono text-[11px] text-vg-danger-600">
                  Skeptic hits: {outcome.skeptic_rule_hits.join(", ")}
                </p>
              ) : null}
              {(z3.violated_covenants ?? []).length > 0 ? (
                <p className="mt-1 font-mono text-[11px] text-vg-danger-600">
                  Z3 UNSAT core: {(z3.violated_covenants ?? []).join(", ")}
                </p>
              ) : null}
            </div>
          </div>

          {outcome.final_decision === "AWAITING_CONSENT" ? (
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                onClick={() => void handleConsent(true)}
                disabled={submitting}
                className="flex-1 rounded bg-vg-forest-950 px-3 py-1.5 text-xs font-semibold text-white hover:bg-vg-emerald-700"
              >
                Confirm &amp; Sign Green Credit Offer
              </button>
              <button
                type="button"
                onClick={() => void handleConsent(false)}
                disabled={submitting}
                className="rounded border border-vg-border-200 bg-white px-3 py-1.5 text-xs font-semibold text-vg-ink-600 hover:text-vg-danger-600"
              >
                Decline
              </button>
            </div>
          ) : null}

          {outcome.final_decision === "APPROVED" ? (
            <button
              type="button"
              onClick={downloadImpactCard}
              className="mt-3 inline-flex items-center gap-1.5 rounded border border-vg-emerald-700 bg-white px-3 py-1.5 text-xs font-semibold text-vg-emerald-700 hover:bg-vg-surface-50"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Download SDG 12 Impact Card</span>
            </button>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
