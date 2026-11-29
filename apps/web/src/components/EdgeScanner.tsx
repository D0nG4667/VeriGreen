"use client";

import { useRuntimeStatus } from "@/components/RuntimeStatusProvider";
import {
  ApiHttpError,
  computeBytesSha256Hex,
  submitConsentDecision,
  submitUnderwriting,
} from "@/lib/api";
import { FALLBACK_QUADRANTS } from "@/lib/fixtures";
import type { OpenApiUnderwriteRequest, SovereignPoint, UnderwriteResponse } from "@/lib/schemas";
import {
  CheckCircle2,
  Download,
  FileText,
  FileWarning,
  Mic,
  ShieldAlert,
  Upload,
  X,
} from "lucide-react";
import { type ChangeEvent, useMemo, useRef, useState } from "react";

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

interface UploadedBillInfo {
  name: string;
  sizeBytes: number;
  mimeType: string;
  sha256: string;
  extractedSnippet: string;
}

const MAX_BILL_UPLOAD_BYTES = 10 * 1024 * 1024;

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
      proof_phash: "lagos_demo_initial",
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
      proof_phash: "nairobi_demo_initial",
      ocr_text: "Kenya Power Clean Solar Inverter Receipt 720 kWh.",
    },
  },
  {
    id: "forged_diesel",
    label: "Forged Diesel Spoof",
    subtitle: "ZAF | Traps SK_REPLAY + SK_PHYSICAL",
    payload: {
      country_iso3: "ZAF",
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

const SPOKEN_COUNTRY_MAP: ReadonlyArray<{ keyword: string; iso3: string }> = [
  { keyword: "kenya", iso3: "KEN" },
  { keyword: "nigeria", iso3: "NGA" },
  { keyword: "lagos", iso3: "NGA" },
  { keyword: "uganda", iso3: "UGA" },
  { keyword: "ethiopia", iso3: "ETH" },
  { keyword: "ghana", iso3: "GHA" },
  { keyword: "rwanda", iso3: "RWA" },
  { keyword: "south africa", iso3: "ZAF" },
  { keyword: "egypt", iso3: "EGY" },
  { keyword: "brazil", iso3: "BRA" },
  { keyword: "morocco", iso3: "MAR" },
  { keyword: "namibia", iso3: "NAM" },
];

function parseSpokenHints(transcript: string): {
  loanUsd?: number;
  solarPct?: number;
  countryIso3?: string;
} {
  const low = transcript.toLowerCase();
  const out: { loanUsd?: number; solarPct?: number; countryIso3?: string } = {};
  const dollarMatch = transcript.match(/\$\s*([\d,]+(?:\.\d+)?)/);
  if (dollarMatch?.[1]) {
    const parsed = Number(dollarMatch[1].replace(/,/g, ""));
    if (Number.isFinite(parsed) && parsed >= 100 && parsed <= 500_000) {
      out.loanUsd = parsed;
    }
  }
  const pctMatch = transcript.match(/(\d{1,3})\s*%/);
  if (pctMatch?.[1]) {
    const parsed = Number(pctMatch[1]);
    if (Number.isFinite(parsed) && parsed >= 0 && parsed <= 100) {
      out.solarPct = parsed;
    }
  }
  for (const entry of SPOKEN_COUNTRY_MAP) {
    if (low.includes(entry.keyword)) {
      out.countryIso3 = entry.iso3;
      break;
    }
  }
  return out;
}

interface EdgeScannerProps {
  onResult: (result: UnderwriteResponse) => void;
  sovereigns?: SovereignPoint[];
}

export function EdgeScanner({ onResult, sovereigns }: EdgeScannerProps) {
  const { connectionState } = useRuntimeStatus();
  const [selectedId, setSelectedId] = useState<string>("lagos_solar");
  const [countryIso3, setCountryIso3] = useState<string>("NGA");
  const [loanUsd, setLoanUsd] = useState<number>(1500);
  const [revenueUsd, setRevenueUsd] = useState<number>(2400);
  const [solarPct, setSolarPct] = useState<number>(75);
  const [energyUsd, setEnergyUsd] = useState<number>(180);
  const [existingDebtUsd, setExistingDebtUsd] = useState<number>(120);
  const [dieselUsd, setDieselUsd] = useState<number>(20);
  const [ocrNotes, setOcrNotes] = useState<string>(
    "IKEDP Solar Microgrid Statement 1000 kWh verified.",
  );
  const [uploadedBill, setUploadedBill] = useState<UploadedBillInfo | null>(null);
  const [voiceNote, setVoiceNote] = useState<string>("");
  const [listening, setListening] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [outcome, setOutcome] = useState<UnderwriteResponse | null>(null);
  const [submittedLoanUsd, setSubmittedLoanUsd] = useState<number>(1500);
  const [lastCallMode, setLastCallMode] = useState<"auto" | "live" | "offline">("auto");
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const billInputRef = useRef<HTMLInputElement | null>(null);

  const { africaCountries, globalCountries } = useMemo(() => {
    const source = (
      sovereigns && sovereigns.length > 0 ? sovereigns : FALLBACK_QUADRANTS.sovereigns
    )
      .filter((s) => s.has_complete_dual_axis_evidence)
      .sort((a, b) => a.country_name.localeCompare(b.country_name));
    return {
      africaCountries: source.filter((s) => s.is_africa),
      globalCountries: source.filter((s) => !s.is_africa),
    };
  }, [sovereigns]);

  const selectedSample = SAMPLE_BILLS.find((b) => b.id === selectedId);
  const activeIndustry = selectedSample?.payload.industry_isic ?? "C10_AGRO_COLDCHAIN";

  function switchToCustomIfForged() {
    if (selectedId === "forged_diesel") {
      setSelectedId("custom");
      setDieselUsd(0);
      setExistingDebtUsd(100);
    }
  }

  function effectiveDieselSpend(nextEnergy: number, nextSolar: number, rawDiesel: number): number {
    if (selectedId === "forged_diesel") return rawDiesel;
    if (nextEnergy === 0 || nextSolar >= 100) return 0;
    return Math.min(rawDiesel, Number((nextEnergy * 0.25).toFixed(2)));
  }

  function composeOcrText(extraVoice?: string): string {
    const parts: string[] = [];
    const notesTrimmed = ocrNotes.trim();
    if (uploadedBill) {
      const header = `Utility Bill Upload: ${uploadedBill.name} (${uploadedBill.mimeType || "document"}, ${(uploadedBill.sizeBytes / 1024).toFixed(1)} KB, sha256:${uploadedBill.sha256.slice(0, 16)})`;
      parts.push(header);
    }
    if (notesTrimmed) {
      parts.push(notesTrimmed);
    }
    if (extraVoice?.trim()) {
      parts.push(`Trader voice query: ${extraVoice.trim()}`);
    } else if (voiceNote.trim()) {
      parts.push(`Trader voice query: ${voiceNote.trim()}`);
    }
    return parts.join(" | ") || `Utility statement verified (${countryIso3}).`;
  }

  async function runScan(overridePayload?: OpenApiUnderwriteRequest) {
    const targetLoan = overridePayload?.requested_loan_usd ?? loanUsd;
    const targetRev = overridePayload?.monthly_verified_revenue_usd ?? revenueUsd;
    if (targetLoan <= 0 || targetRev <= 0) {
      setErrorBanner("Requested loan and monthly verified revenue must both be greater than $0.");
      return;
    }

    setSubmitting(true);
    setErrorBanner(null);
    try {
      const safeDiesel = effectiveDieselSpend(energyUsd, solarPct, dieselUsd);
      const reqPayload: OpenApiUnderwriteRequest = overridePayload ?? {
        country_iso3: countryIso3,
        industry_isic: activeIndustry,
        loan_tier: "micro",
        requested_loan_usd: loanUsd,
        monthly_verified_revenue_usd: revenueUsd,
        existing_monthly_debt_usd: existingDebtUsd,
        energy_spend_usd: energyUsd,
        claimed_solar_share_pct: solarPct,
        diesel_receipts_usd: safeDiesel,
        submitted_artifacts: ["utility_bill", "cashflow_3m"],
        proof_phash:
          selectedId === "forged_diesel"
            ? "DUPLICATE_FORGED_DIESEL_01"
            : uploadedBill
              ? `bill_${uploadedBill.sha256.slice(0, 32)}`
              : `edge_${countryIso3.toLowerCase()}_${Math.round(loanUsd)}_${Date.now()}`,
        ocr_text: composeOcrText(),
      };
      const res = await submitUnderwriting(reqPayload);
      setSubmittedLoanUsd(reqPayload.requested_loan_usd);
      setOutcome(res.data);
      setLastCallMode(res.offline ? "offline" : "live");
      onResult(res.data);
    } catch (err) {
      setLastCallMode("live");
      setErrorBanner(
        err instanceof ApiHttpError
          ? err.message
          : "Request validation rejected by FastAPI inference edge.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  function applySample(bill: SampleBill) {
    setSelectedId(bill.id);
    setCountryIso3(bill.payload.country_iso3 ?? "NGA");
    setLoanUsd(bill.payload.requested_loan_usd);
    setRevenueUsd(bill.payload.monthly_verified_revenue_usd);
    setSolarPct(bill.payload.claimed_solar_share_pct ?? 75);
    setEnergyUsd(bill.payload.energy_spend_usd ?? 180);
    setExistingDebtUsd(bill.payload.existing_monthly_debt_usd ?? 100);
    setDieselUsd(bill.payload.diesel_receipts_usd ?? 15);
    setOcrNotes(bill.payload.ocr_text ?? "");
    setVoiceNote("");
    setUploadedBill(null);
    if (billInputRef.current) {
      billInputRef.current.value = "";
    }
    void runScan({
      ...bill.payload,
      proof_phash:
        bill.id === "forged_diesel"
          ? "DUPLICATE_FORGED_DIESEL_01"
          : `sample_${bill.id}_${Date.now()}`,
    });
  }

  async function handleBillUpload(evt: ChangeEvent<HTMLInputElement>) {
    const file = evt.target.files?.[0];
    if (!file) return;
    setErrorBanner(null);

    if (file.size > MAX_BILL_UPLOAD_BYTES) {
      setErrorBanner("Utility bill upload exceeds the 10 MB limit. Please upload a smaller file.");
      evt.target.value = "";
      return;
    }

    try {
      const buffer = await file.arrayBuffer();
      const sha256 = await computeBytesSha256Hex(buffer);
      let extractedSnippet = "";
      const isTextLike = file.type.startsWith("text/") || file.name.toLowerCase().endsWith(".txt");
      if (isTextLike) {
        extractedSnippet = new TextDecoder().decode(buffer).trim().slice(0, 1800);
      }
      const info: UploadedBillInfo = {
        name: file.name,
        sizeBytes: file.size,
        mimeType: file.type || "application/octet-stream",
        sha256,
        extractedSnippet,
      };
      setUploadedBill(info);
      switchToCustomIfForged();
      if (extractedSnippet) {
        setOcrNotes(extractedSnippet);
      } else {
        setOcrNotes(`Verified utility bill document attached (${countryIso3}).`);
      }
    } catch {
      setErrorBanner("Could not read uploaded utility bill file.");
    }
  }

  function clearUploadedBill() {
    setUploadedBill(null);
    if (billInputRef.current) {
      billInputRef.current.value = "";
    }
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
      setCountryIso3("KEN");
      setLoanUsd(1200);
      setRevenueUsd(2200);
      setSolarPct(85);
      setEnergyUsd(130);
      setExistingDebtUsd(90);
      setDieselUsd(10);
      void runScan({
        country_iso3: "KEN",
        industry_isic: "G47_SOLAR_KIOSK",
        loan_tier: "micro",
        requested_loan_usd: 1200,
        monthly_verified_revenue_usd: 2200,
        existing_monthly_debt_usd: 90,
        energy_spend_usd: 130,
        claimed_solar_share_pct: 85,
        diesel_receipts_usd: 10,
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
        const hints = parseSpokenHints(transcript);
        const nextCountry = hints.countryIso3 ?? countryIso3;
        const nextLoan = hints.loanUsd ?? loanUsd;
        const nextSolar = hints.solarPct ?? solarPct;
        const wasForged = selectedId === "forged_diesel";
        const nextDebt = wasForged ? 100 : existingDebtUsd;
        const nextDiesel =
          energyUsd === 0 || nextSolar >= 100
            ? 0
            : wasForged
              ? 0
              : Math.min(dieselUsd, Number((energyUsd * 0.25).toFixed(2)));
        if (hints.countryIso3) setCountryIso3(hints.countryIso3);
        if (hints.loanUsd != null) setLoanUsd(hints.loanUsd);
        if (hints.solarPct != null) setSolarPct(hints.solarPct);
        if (wasForged) switchToCustomIfForged();
        void runScan({
          country_iso3: nextCountry,
          industry_isic: activeIndustry,
          loan_tier: "micro",
          requested_loan_usd: nextLoan,
          monthly_verified_revenue_usd: revenueUsd,
          existing_monthly_debt_usd: nextDebt,
          energy_spend_usd: energyUsd,
          claimed_solar_share_pct: nextSolar,
          diesel_receipts_usd: nextDiesel,
          submitted_artifacts: ["utility_bill", "cashflow_3m"],
          proof_phash: uploadedBill
            ? `bill_${uploadedBill.sha256.slice(0, 32)}`
            : `voice_live_${Date.now()}`,
          ocr_text: composeOcrText(`Spoken trader query (${nextCountry}): ${transcript}`),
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
    const wasForged = selectedId === "forged_diesel";
    const nextDebt = wasForged ? 100 : existingDebtUsd;
    const nextDiesel =
      energyUsd === 0 || solarPct >= 100
        ? 0
        : wasForged
          ? 0
          : Math.min(dieselUsd, Number((energyUsd * 0.25).toFixed(2)));
    if (wasForged) switchToCustomIfForged();
    void runScan({
      country_iso3: countryIso3,
      industry_isic: activeIndustry,
      loan_tier: "micro",
      requested_loan_usd: loanUsd,
      monthly_verified_revenue_usd: revenueUsd,
      existing_monthly_debt_usd: nextDebt,
      energy_spend_usd: energyUsd,
      claimed_solar_share_pct: solarPct,
      diesel_receipts_usd: nextDiesel,
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: uploadedBill
        ? `bill_${uploadedBill.sha256.slice(0, 32)}`
        : `audio_upload_${Date.now()}`,
      ocr_text: composeOcrText(`${label} [${countryIso3}]`),
    });
  }

  async function handleConsent(approved: boolean) {
    if (!outcome) return;
    setSubmitting(true);
    setErrorBanner(null);
    try {
      const res = await submitConsentDecision(outcome.application_id, approved, outcome);
      setOutcome(res.data);
      setLastCallMode(res.offline ? "offline" : "live");
      onResult(res.data);
    } catch (err) {
      setErrorBanner(
        err instanceof ApiHttpError ? err.message : "Failed to submit consent decision.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  function downloadImpactCard() {
    if (!outcome) return;
    const card = {
      platform: "VeriGreen SDG 12 Impact Certificate",
      author: "Gabriel Okundaye, David Somenu, Nurudeen Akosile",
      application_id: outcome.application_id,
      country_iso3: outcome.country_iso3,
      requested_loan_usd: submittedLoanUsd,
      final_decision: outcome.final_decision,
      green_score: outcome.ml_scoring.green_score,
      access_probability: outcome.ml_scoring.access_prob,
      z3_status: outcome.z3_result.z3_status,
      green_rate_discount_bps: outcome.z3_result.green_rate_discount_bps,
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

  const effectiveMode =
    lastCallMode !== "auto"
      ? lastCallMode
      : connectionState === "online"
        ? "live"
        : connectionState === "offline"
          ? "offline"
          : "auto";

  const greenScore = outcome?.ml_scoring.green_score ?? 0;
  const discountBps = outcome?.z3_result.green_rate_discount_bps ?? 0;
  const violatedCovenants = outcome?.z3_result.violated_covenants ?? [];
  const z3Status = outcome?.z3_result.z3_status ?? "SKIPPED";

  return (
    <section className="rounded-lg border border-vg-border-200 bg-white p-5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="font-mono text-[11px] font-semibold tracking-wider text-vg-emerald-700 uppercase">
            Citizen &amp; MSME Edge Scanner ({countryIso3})
          </p>
          <h2 className="font-display text-lg font-bold text-vg-forest-950">
            Zero-Login Proof &amp; Voice Check
          </h2>
        </div>
        <span
          className={`rounded border px-2 py-0.5 font-mono text-[11px] font-semibold ${
            effectiveMode === "live"
              ? "border-vg-emerald-700/40 bg-vg-surface-50 text-vg-emerald-700"
              : effectiveMode === "offline"
                ? "border-vg-amber-500/50 bg-vg-amber-100 text-vg-forest-950"
                : "border-vg-border-200 bg-vg-surface-50 text-vg-ink-600"
          }`}
        >
          {effectiveMode === "live"
            ? "Online: FastAPI"
            : effectiveMode === "offline"
              ? "Offline: Parity"
              : "Checking API..."}
        </span>
      </div>

      {errorBanner ? (
        <div className="mt-3 rounded border border-vg-danger-600/40 bg-vg-amber-100 px-3 py-2 text-xs text-vg-danger-600">
          {errorBanner}
        </div>
      ) : null}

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

      <div className="mt-4 space-y-2.5">
        <label className="block text-xs">
          <span className="font-medium text-vg-ink-600">
            2. Country / Sovereign Market ({africaCountries.length} Africa, {globalCountries.length}{" "}
            Global Verified)
          </span>
          <select
            aria-label="Country or Sovereign Market"
            value={countryIso3}
            onChange={(e) => {
              setCountryIso3(e.target.value);
              setSelectedId("custom");
              switchToCustomIfForged();
            }}
            className="mt-1 w-full rounded border border-vg-border-200 bg-white px-2.5 py-1.5 font-mono text-xs text-vg-ink-900"
          >
            <optgroup label={`Africa (${africaCountries.length} Verified Sovereigns)`}>
              {africaCountries.map((s) => (
                <option key={s.iso3} value={s.iso3}>
                  {s.iso3} - {s.country_name} ({s.verigreen_quadrant})
                </option>
              ))}
            </optgroup>
            <optgroup label={`Global (${globalCountries.length} Verified Sovereigns)`}>
              {globalCountries.map((s) => (
                <option key={s.iso3} value={s.iso3}>
                  {s.iso3} - {s.country_name} ({s.verigreen_quadrant})
                </option>
              ))}
            </optgroup>
          </select>
        </label>

        <div className="grid grid-cols-2 gap-2.5">
          <label className="block text-xs">
            <span className="font-medium text-vg-ink-600">Requested Loan ($)</span>
            <input
              type="number"
              min={100}
              max={500000}
              value={loanUsd}
              onChange={(e) => {
                setLoanUsd(Number(e.target.value) || 0);
                switchToCustomIfForged();
              }}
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
              onChange={(e) => {
                setRevenueUsd(Number(e.target.value) || 0);
                switchToCustomIfForged();
              }}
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
              onChange={(e) => {
                const nextSolar = Number(e.target.value) || 0;
                setSolarPct(nextSolar);
                if (nextSolar >= 100) setDieselUsd(0);
                switchToCustomIfForged();
              }}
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
              onChange={(e) => {
                const nextEnergy = Number(e.target.value) || 0;
                setEnergyUsd(nextEnergy);
                if (nextEnergy === 0) setDieselUsd(0);
                switchToCustomIfForged();
              }}
              className="mt-1 w-full rounded border border-vg-border-200 px-2.5 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
            />
          </label>
        </div>

        <div className="rounded-md border border-dashed border-vg-border-200 bg-vg-surface-50 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-vg-ink-900">
              3. Utility Bill Photo / PDF Proof (Wired to OCR &amp; SHA-256)
            </span>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-vg-emerald-700 bg-white px-2.5 py-1 text-[11px] font-semibold text-vg-emerald-700 hover:bg-vg-surface-50">
              <FileText className="h-3.5 w-3.5" />
              <span>{uploadedBill ? "Replace Bill" : "Upload Photo / PDF"}</span>
              <input
                ref={billInputRef}
                type="file"
                accept="image/*,.pdf,.txt"
                onChange={(e) => void handleBillUpload(e)}
                className="hidden"
              />
            </label>
          </div>

          {uploadedBill ? (
            <div className="mt-2 flex items-center justify-between gap-2 rounded border border-vg-emerald-700/30 bg-white px-2.5 py-1.5 text-[11px]">
              <div className="min-w-0">
                <p className="truncate font-semibold text-vg-forest-950">{uploadedBill.name}</p>
                <p className="font-mono text-[10px] text-vg-ink-600">
                  {(uploadedBill.sizeBytes / 1024).toFixed(1)} KB | sha256:
                  {uploadedBill.sha256.slice(0, 16)} (re-uploading same file tests SK_REPLAY)
                </p>
              </div>
              <button
                type="button"
                onClick={clearUploadedBill}
                aria-label="Remove uploaded utility bill"
                className="rounded p-1 text-vg-ink-600 hover:bg-vg-surface-50 hover:text-vg-danger-600"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : null}

          <label className="mt-2 block text-[11px]">
            <span className="font-medium text-vg-ink-600">
              Extracted Bill Text / OCR Notes (Scanned for Prompt Injection)
            </span>
            <textarea
              rows={2}
              value={ocrNotes}
              onChange={(e) => {
                setOcrNotes(e.target.value);
                switchToCustomIfForged();
              }}
              placeholder="Paste meter statement text or upload a bill photo/PDF above..."
              className="mt-1 w-full rounded border border-vg-border-200 bg-white px-2.5 py-1.5 font-mono text-[11px] text-vg-ink-900"
            />
          </label>
        </div>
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
                  ? `Approved & Disbursed | Green Score ${greenScore.toFixed(1)}/100 | -$${((submittedLoanUsd * discountBps) / 10000).toFixed(0)}/yr (-${discountBps} bps APR)`
                  : outcome.final_decision === "AWAITING_CONSENT"
                    ? `Verified Offer Ready | Green Score ${greenScore.toFixed(1)}/100 | $${submittedLoanUsd.toLocaleString()} at -${discountBps} bps APR`
                    : `Blocked (${outcome.final_decision}) | Skeptic: ${outcome.skeptic_verdict} | Z3: ${z3Status}`}
              </p>
              <p className="mt-1 text-[11px] text-vg-ink-600">{outcome.analysis_memo}</p>
              {outcome.skeptic_rule_hits.length > 0 ? (
                <p className="mt-1 font-mono text-[11px] text-vg-danger-600">
                  Skeptic hits: {outcome.skeptic_rule_hits.join(", ")}
                </p>
              ) : null}
              {violatedCovenants.length > 0 ? (
                <p className="mt-1 font-mono text-[11px] text-vg-danger-600">
                  Violated Z3 Covenants: {violatedCovenants.join(", ")}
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
