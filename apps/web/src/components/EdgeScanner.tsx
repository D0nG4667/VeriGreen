"use client";

import { LocaleCurrencySwitcher, useLocaleCurrency } from "@/components/LocaleCurrencyProvider";
import { useRuntimeStatus } from "@/components/RuntimeStatusProvider";
import { UnderwritingResultPanel } from "@/components/UnderwritingResultPanel";
import { useUnderwritingFlow } from "@/hooks/useUnderwritingFlow";
import { ApiHttpError, extractBillUpload } from "@/lib/api";
import { FALLBACK_QUADRANTS } from "@/lib/fixtures";
import { formatDisplayMoney, fxDisclosureText } from "@/lib/i18n";
import type { OpenApiUnderwriteRequest, SovereignPoint, UnderwriteResponse } from "@/lib/schemas";
import { Camera, ChevronDown, FileText, Mic, ShieldCheck, Upload, X } from "lucide-react";
import { type ChangeEvent, useEffect, useMemo, useRef, useState } from "react";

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
  stop?: () => void;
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
  proofPhash: string;
  sha256: string;
  extractedSnippet: string;
  energySpendUsd: number | null;
  kwh: number | null;
  unitTariffUsd: number | null;
  hasEditingSoftwareExif: boolean;
  promptInjectionHits: string[];
  ephemeralPhotoDeleted: boolean;
}

const MAX_BILL_UPLOAD_BYTES = 10 * 1024 * 1024;
const QUICK_AMOUNTS_USD = [500, 1200, 1500, 3000] as const;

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
    subtitle: "ZAF | Duplicate bill + diesel mismatch",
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
  onResult?: (result: UnderwriteResponse) => void;
  sovereigns?: SovereignPoint[];
  onReplayIntro?: () => void;
}

/** Camera-first bill capture & Edge proof runner (Figma frame 1:1678). */
export function EdgeScanner({ onResult, sovereigns, onReplayIntro }: EdgeScannerProps) {
  const { connectionState } = useRuntimeStatus();
  const { currency, t, speechLang } = useLocaleCurrency();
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
  const [extractingBill, setExtractingBill] = useState<boolean>(false);
  const [cameraOpen, setCameraOpen] = useState<boolean>(false);
  const [voiceNote, setVoiceNote] = useState<string>("");
  const [listening, setListening] = useState<boolean>(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const flow = useUnderwritingFlow(onResult);
  const submitting = flow.state.phase === "streaming" || flow.state.phase === "consent";

  const billInputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstanceLike | null>(null);
  const mountedRef = useRef<boolean>(true);

  function stopCameraStream() {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    setCameraOpen(false);
  }

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (streamRef.current) {
        for (const track of streamRef.current.getTracks()) {
          track.stop();
        }
        streamRef.current = null;
      }
      recognitionRef.current?.stop?.();
      recognitionRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (cameraOpen && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [cameraOpen]);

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
  const fxNote = fxDisclosureText(currency);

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
      const header = `Utility Bill Upload: ${uploadedBill.name} (${uploadedBill.mimeType}, ${(uploadedBill.sizeBytes / 1024).toFixed(1)} KB, sha256:${uploadedBill.sha256.slice(0, 16)})`;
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

  function billForensicFields(): Partial<OpenApiUnderwriteRequest> {
    if (!uploadedBill) return {};
    return {
      kwh: uploadedBill.kwh ?? undefined,
      unit_tariff_usd: uploadedBill.unitTariffUsd ?? undefined,
      declared_total_usd: uploadedBill.energySpendUsd ?? undefined,
      has_editing_software_exif: uploadedBill.hasEditingSoftwareExif,
    };
  }

  async function processBillFile(file: File) {
    setErrorBanner(null);
    if (file.size > MAX_BILL_UPLOAD_BYTES) {
      setErrorBanner("Utility bill upload exceeds the 10 MB limit. Please upload a smaller file.");
      return;
    }
    setExtractingBill(true);
    try {
      const { data } = await extractBillUpload(file, countryIso3);
      setUploadedBill({
        name: data.filename,
        sizeBytes: data.size_bytes,
        mimeType: data.mime_type,
        proofPhash: data.proof_phash,
        sha256: data.sha256_hex,
        extractedSnippet: data.extracted_text,
        energySpendUsd: data.energy_spend_usd ?? null,
        kwh: data.kwh ?? null,
        unitTariffUsd: data.unit_tariff_usd ?? null,
        hasEditingSoftwareExif: data.has_editing_software_exif,
        promptInjectionHits: data.prompt_injection_hits,
        ephemeralPhotoDeleted: data.ephemeral_photo_deleted,
      });
      switchToCustomIfForged();
      if (data.extracted_text) setOcrNotes(data.extracted_text);
      if (data.energy_spend_usd != null) setEnergyUsd(data.energy_spend_usd);
      if (data.claimed_solar_share_pct != null) setSolarPct(data.claimed_solar_share_pct);
    } catch (err) {
      setErrorBanner(
        err instanceof ApiHttpError ? err.message : "Could not read uploaded utility bill file.",
      );
    } finally {
      setExtractingBill(false);
    }
  }

  async function openCameraOrFilePicker() {
    setErrorBanner(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      billInputRef.current?.click();
      return;
    }
    stopCameraStream();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      if (!mountedRef.current) {
        for (const track of stream.getTracks()) track.stop();
        return;
      }
      streamRef.current = stream;
      setCameraOpen(true);
    } catch {
      billInputRef.current?.click();
    }
  }

  async function captureCameraFrame() {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
      stopCameraStream();
      billInputRef.current?.click();
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      stopCameraStream();
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    stopCameraStream();
    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((out) => resolve(out), "image/jpeg", 0.9),
    );
    if (!blob) return;
    const captured = new File([blob], `bill_capture_${Date.now()}.jpg`, { type: "image/jpeg" });
    await processBillFile(captured);
  }

  async function runScan(overridePayload?: OpenApiUnderwriteRequest) {
    const targetLoan = overridePayload?.requested_loan_usd ?? loanUsd;
    const targetRev = overridePayload?.monthly_verified_revenue_usd ?? revenueUsd;
    if (targetLoan <= 0 || targetRev <= 0) {
      setErrorBanner("Requested loan and monthly verified revenue must both be greater than $0.");
      return;
    }

    setErrorBanner(null);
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
      ...billForensicFields(),
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash:
        selectedId === "forged_diesel"
          ? "DUPLICATE_FORGED_DIESEL_01"
          : uploadedBill
            ? uploadedBill.proofPhash
            : `edge_${countryIso3.toLowerCase()}_${Math.round(loanUsd)}_${Date.now()}`,
      ocr_text: composeOcrText(),
    };
    await flow.run(reqPayload);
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
    await processBillFile(file);
  }

  function clearUploadedBill() {
    setUploadedBill(null);
    if (billInputRef.current) {
      billInputRef.current.value = "";
    }
  }

  function handleVoiceQuery() {
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop?.();
      recognitionRef.current = null;
      setListening(false);
      return;
    }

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
        ...billForensicFields(),
        submitted_artifacts: ["utility_bill", "cashflow_3m"],
        proof_phash: uploadedBill ? uploadedBill.proofPhash : `voice_fallback_${Date.now()}`,
        ocr_text: sampleTranscript,
      });
      return;
    }

    const rec = new Recognition();
    recognitionRef.current = rec;
    rec.lang = speechLang;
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
          ...billForensicFields(),
          submitted_artifacts: ["utility_bill", "cashflow_3m"],
          proof_phash: uploadedBill ? uploadedBill.proofPhash : `voice_live_${Date.now()}`,
          ocr_text: composeOcrText(`Spoken trader query (${nextCountry}): ${transcript}`),
        });
      }
      recognitionRef.current = null;
      setListening(false);
    };
    rec.onerror = () => {
      recognitionRef.current = null;
      setListening(false);
    };
    rec.onend = () => {
      recognitionRef.current = null;
      setListening(false);
    };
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
      ...billForensicFields(),
      submitted_artifacts: ["utility_bill", "cashflow_3m"],
      proof_phash: uploadedBill ? uploadedBill.proofPhash : `audio_upload_${Date.now()}`,
      ocr_text: composeOcrText(`${label} [${countryIso3}]`),
    });
  }

  const effectiveMode =
    flow.state.dataSource === "live_proof"
      ? "live"
      : flow.state.dataSource === "offline_parity"
        ? "offline"
        : connectionState === "online"
          ? "live"
          : connectionState === "offline"
            ? "offline"
            : "auto";

  const selectedCountryName =
    [...africaCountries, ...globalCountries].find((s) => s.iso3 === countryIso3)?.country_name ??
    null;

  return (
    <section className="space-y-4 rounded-xl border border-vg-border-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-[11px] font-semibold tracking-wider text-vg-emerald-700 uppercase">
            {t.scannerTag} ({countryIso3})
          </span>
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
              ? "Live"
              : effectiveMode === "offline"
                ? "Offline mode"
                : "Connecting..."}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <LocaleCurrencySwitcher />
          {onReplayIntro ? (
            <button
              type="button"
              onClick={onReplayIntro}
              className="text-[11px] font-semibold text-vg-emerald-700 underline-offset-2 hover:underline"
            >
              {t.replayIntroBtn}
            </button>
          ) : null}
        </div>
      </div>

      <div className="rounded-xl bg-vg-surface-50 px-4 py-3">
        <h2 className="font-display text-xl font-bold text-vg-forest-950">{t.captureHeading}</h2>
        <p className="mt-0.5 text-xs text-vg-ink-700">{t.privacyNote}</p>
      </div>

      {errorBanner ? (
        <div
          role="alert"
          className="rounded border border-vg-danger-600/40 bg-vg-amber-100 px-3 py-2 text-xs text-vg-danger-600"
        >
          {errorBanner}
        </div>
      ) : null}

      <div className="rounded-2xl bg-vg-forest-950 p-4 text-white">
        <div className="flex min-h-48 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-vg-emerald-500/70 p-4 text-center">
          {cameraOpen ? (
            <div className="w-full space-y-3">
              <video
                ref={videoRef}
                playsInline
                muted
                autoPlay
                className="mx-auto max-h-56 w-full rounded-lg bg-black object-cover"
              />
              <div className="flex flex-wrap justify-center gap-2">
                <button
                  type="button"
                  onClick={() => void captureCameraFrame()}
                  className="rounded-xl bg-vg-emerald-700 px-4 py-2 text-xs font-bold text-white hover:bg-vg-emerald-500 hover:text-vg-forest-950"
                >
                  {t.capturePhotoBtn}
                </button>
                <button
                  type="button"
                  onClick={stopCameraStream}
                  className="rounded-xl border border-white/30 px-3 py-2 text-xs font-semibold text-white hover:bg-white/10"
                >
                  {t.cancelCameraBtn}
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-white/10">
                <Camera className="h-5 w-5 text-vg-emerald-500" aria-hidden="true" />
              </div>
              <div className="flex flex-wrap items-center justify-center gap-2">
                <button
                  type="button"
                  onClick={() => void openCameraOrFilePicker()}
                  disabled={extractingBill}
                  className="inline-flex items-center gap-2 rounded-xl bg-vg-emerald-700 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-vg-emerald-500 hover:text-vg-forest-950 disabled:opacity-50"
                >
                  <Camera className="h-4 w-4" aria-hidden="true" />
                  <span>{extractingBill ? "Checking bill..." : t.snapBillCta}</span>
                </button>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-white/30 px-3 py-2.5 text-xs font-semibold text-white hover:bg-white/10">
                  <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{uploadedBill ? "Replace Bill" : t.uploadFileCta}</span>
                  <input
                    ref={billInputRef}
                    type="file"
                    accept="image/*,.pdf,.txt"
                    aria-label={t.uploadFileCta}
                    onChange={(e) => void handleBillUpload(e)}
                    className="sr-only"
                  />
                </label>
              </div>
              <span className="rounded-full bg-vg-surface-50 px-3 py-0.5 text-[11px] font-bold text-vg-forest-900">
                {t.z3BadgeNote}
              </span>
            </>
          )}
        </div>

        {uploadedBill ? (
          <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-vg-emerald-500/40 bg-vg-forest-900 px-3 py-2 text-xs">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-vg-emerald-500" />
                <span className="truncate font-semibold text-white">{uploadedBill.name}</span>
              </div>
              <p className="mt-0.5 font-mono text-[10px] text-white/75">
                {uploadedBill.ephemeralPhotoDeleted ? `${t.photoDeletedNote} | ` : ""}
                {(uploadedBill.sizeBytes / 1024).toFixed(1)} KB |{" "}
                {uploadedBill.proofPhash.slice(0, 18)}
                {uploadedBill.hasEditingSoftwareExif ? " | Edited image metadata found" : ""}
                {uploadedBill.promptInjectionHits.length > 0
                  ? " | Suspicious instruction text flagged"
                  : ""}
              </p>
            </div>
            <button
              type="button"
              onClick={clearUploadedBill}
              aria-label="Remove uploaded utility bill"
              className="rounded p-1 text-white/75 hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : null}
      </div>

      <div className="space-y-2.5 rounded-xl border border-vg-border-200 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label htmlFor="edge-loan-amount" className="text-xs font-bold text-vg-ink-900">
            {t.requestAmountLabel} (USD)
          </label>
          <span className="font-mono text-[11px] font-semibold text-vg-emerald-700">
            {formatDisplayMoney(loanUsd, currency)}
          </span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {QUICK_AMOUNTS_USD.map((amt) => (
            <button
              key={amt}
              type="button"
              onClick={() => {
                setLoanUsd(amt);
                switchToCustomIfForged();
              }}
              className={`rounded-lg border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                loanUsd === amt
                  ? "border-vg-forest-950 bg-vg-forest-950 text-white"
                  : "border-vg-border-200 bg-vg-surface-50 text-vg-forest-950 hover:border-vg-emerald-700"
              }`}
            >
              {formatDisplayMoney(amt, currency)}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <div className="flex min-w-0 flex-1 items-center rounded-xl border border-vg-border-200 bg-white px-3">
            <span className="pr-1.5 font-mono text-xs font-bold text-vg-ink-600" aria-hidden="true">
              USD $
            </span>
            <input
              id="edge-loan-amount"
              type="number"
              min={100}
              max={500000}
              value={loanUsd}
              onChange={(e) => {
                setLoanUsd(Number(e.target.value) || 0);
                switchToCustomIfForged();
              }}
              className="min-w-0 flex-1 py-2 font-mono text-sm font-semibold text-vg-ink-900 outline-none tabular-nums-strict"
            />
          </div>
          <button
            type="button"
            onClick={() => void runScan()}
            disabled={submitting}
            className="rounded-xl bg-vg-forest-950 px-5 py-2 text-sm font-bold text-white transition hover:bg-vg-forest-900 disabled:opacity-50"
          >
            {submitting ? t.checkingBtn : t.checkBtn}
          </button>
        </div>

        {fxNote ? <p className="text-[11px] text-vg-ink-600">{fxNote}</p> : null}
      </div>

      <div>
        <p className="text-[11px] font-semibold text-vg-ink-600 uppercase">
          {t.quickSamplesHeading}
        </p>
        <div className="mt-1.5 grid gap-1.5">
          {SAMPLE_BILLS.map((bill) => (
            <button
              key={bill.id}
              type="button"
              onClick={() => applySample(bill)}
              className={`rounded-lg border px-3 py-2 text-left transition ${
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

      <details className="rounded-xl border border-vg-border-200 bg-vg-surface-50 px-3.5 py-2.5">
        <summary className="flex cursor-pointer list-none items-center justify-between text-xs font-bold text-vg-forest-950">
          <span>{t.editDetailsToggle}</span>
          <ChevronDown className="h-4 w-4 text-vg-ink-600" aria-hidden="true" />
        </summary>

        <div className="mt-3 space-y-3">
          <label className="block text-xs">
            <span className="font-medium text-vg-ink-600">
              Country / Sovereign Market ({africaCountries.length} Africa, {globalCountries.length}{" "}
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

          <div className="grid grid-cols-3 gap-2">
            <label className="block text-xs">
              <span className="font-medium text-vg-ink-600">Revenue ($)</span>
              <input
                type="number"
                min={100}
                max={5000000}
                value={revenueUsd}
                onChange={(e) => {
                  setRevenueUsd(Number(e.target.value) || 0);
                  switchToCustomIfForged();
                }}
                className="mt-1 w-full rounded border border-vg-border-200 bg-white px-2 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-vg-ink-600">Solar (%)</span>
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
                className="mt-1 w-full rounded border border-vg-border-200 bg-white px-2 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium text-vg-ink-600">Energy ($)</span>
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
                className="mt-1 w-full rounded border border-vg-border-200 bg-white px-2 py-1.5 font-mono text-xs text-vg-ink-900 tabular-nums-strict"
              />
            </label>
          </div>

          <label className="block text-[11px]">
            <span className="font-medium text-vg-ink-600">
              Extracted Bill Text / Notes (Checked for tampering and hidden commands)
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

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleVoiceQuery}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-semibold transition ${
                listening
                  ? "border-vg-amber-500 bg-vg-amber-100 text-vg-ink-900"
                  : "border-vg-border-200 bg-white text-vg-ink-900 hover:border-vg-emerald-700"
              }`}
            >
              <Mic className="h-3.5 w-3.5 text-vg-emerald-700" />
              <span>{listening ? t.listeningBtn : t.voiceBtn}</span>
            </button>
            <label className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-vg-border-200 bg-white px-2.5 py-1.5 text-xs font-medium text-vg-ink-600 hover:border-vg-emerald-700">
              <Upload className="h-3.5 w-3.5" />
              <span>{t.audioBtn}</span>
              <input type="file" accept="audio/*" onChange={handleAudioUpload} className="hidden" />
            </label>
          </div>
        </div>
      </details>

      {voiceNote ? (
        <p className="rounded border border-vg-border-200 bg-vg-amber-100 px-2.5 py-1.5 text-[11px] text-vg-ink-900">
          Voice input: {voiceNote}
        </p>
      ) : null}

      <UnderwritingResultPanel
        state={flow.state}
        countryName={selectedCountryName}
        onToggleSwitch={flow.toggleSwitch}
        onDecide={(approved) => void flow.decide(approved)}
      />
    </section>
  );
}
