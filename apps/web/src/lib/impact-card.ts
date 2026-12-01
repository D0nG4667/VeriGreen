import type { ProofDataSource } from "@/hooks/useUnderwritingFlow";
import QRCode from "qrcode";
import { VERIGREEN_CHART_PALETTE } from "./palette";
import type { UnderwriteResponse } from "./schemas";

export const IMPACT_CARD_AUTHORS = "Gabriel Okundaye, David Somenu, Nurudeen Akosile";

export interface ImpactCardData {
  applicationId: string;
  countryIso3: string;
  countryName: string | null;
  principalUsd: number | null;
  approvedRateBps: number | null;
  discountBps: number;
  interestSavedUsd: number | null;
  greenScore: number;
  financialReadiness: number;
  z3Status: string;
  skepticVerdict: string;
  tco2eAvoidedAnnual: number;
  kwhDisplacedAnnual: number;
  gridFactorGco2PerKwh: number | null;
  impactMethodNote: string;
  recordHash: string | null;
  dataSource: ProofDataSource;
  verifyUrl: string | null;
  qrPayload: string;
  issuedAtIso: string;
}

export function isOfflineApplicationId(applicationId: string): boolean {
  return applicationId.startsWith("offline_");
}

export function buildImpactCardData(
  outcome: UnderwriteResponse,
  dataSource: ProofDataSource,
  origin: string,
  countryName: string | null,
): ImpactCardData {
  const offlineId =
    isOfflineApplicationId(outcome.application_id) || dataSource === "offline_parity";
  const verifyUrl = offlineId
    ? null
    : `${origin}/trace?application_id=${encodeURIComponent(outcome.application_id)}`;
  const qrPayload = verifyUrl ?? `verigreen:proof:${outcome.record_hash ?? outcome.application_id}`;
  return {
    applicationId: outcome.application_id,
    countryIso3: outcome.country_iso3,
    countryName,
    principalUsd: outcome.offer_terms?.principal_usd ?? null,
    approvedRateBps: outcome.offer_terms?.approved_rate_bps ?? null,
    discountBps: outcome.z3_result.green_rate_discount_bps,
    interestSavedUsd: outcome.offer_terms?.interest_saved_usd ?? null,
    greenScore: outcome.ml_scoring.green_score,
    financialReadiness: outcome.ml_scoring.access_prob * 100,
    z3Status: outcome.z3_result.z3_status,
    skepticVerdict: outcome.skeptic_verdict,
    tco2eAvoidedAnnual: outcome.sdg12_impact?.tco2e_avoided_annual ?? 0,
    kwhDisplacedAnnual: outcome.sdg12_impact?.kwh_displaced_annual ?? 0,
    gridFactorGco2PerKwh: outcome.sdg12_impact?.grid_factor_gco2_per_kwh ?? null,
    impactMethodNote:
      outcome.sdg12_impact?.method_note ?? "Impact estimate unavailable for this proof.",
    recordHash: outcome.record_hash ?? null,
    dataSource,
    verifyUrl,
    qrPayload,
    issuedAtIso: new Date().toISOString(),
  };
}

export function impactCardAuditJson(data: ImpactCardData): string {
  return JSON.stringify(
    {
      platform: "VeriGreen SDG 12 Impact Certificate",
      author: IMPACT_CARD_AUTHORS,
      application_id: data.applicationId,
      country_iso3: data.countryIso3,
      data_source: data.dataSource,
      principal_usd: data.principalUsd,
      approved_rate_bps: data.approvedRateBps,
      green_rate_discount_bps: data.discountBps,
      interest_saved_usd: data.interestSavedUsd,
      green_score: data.greenScore,
      financial_readiness: Number(data.financialReadiness.toFixed(2)),
      z3_status: data.z3Status,
      skeptic_verdict: data.skepticVerdict,
      sdg12_estimate: {
        tco2e_avoided_annual: data.tco2eAvoidedAnnual,
        kwh_displaced_annual: data.kwhDisplacedAnnual,
        grid_factor_gco2_per_kwh: data.gridFactorGco2PerKwh,
        method_note: data.impactMethodNote,
      },
      record_hash: data.recordHash,
      verify_url: data.verifyUrl,
      issued_at: data.issuedAtIso,
    },
    null,
    2,
  );
}

export async function renderQrDataUrl(payload: string): Promise<string> {
  return QRCode.toDataURL(payload, {
    errorCorrectionLevel: "M",
    margin: 1,
    width: 320,
    color: { dark: VERIGREEN_CHART_PALETTE.forest950, light: `${VERIGREEN_CHART_PALETTE.white}FF` },
  });
}

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function wrapText(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  maxWidth: number,
  lineHeight: number,
): number {
  const words = text.split(" ");
  let line = "";
  let cursorY = y;
  for (const word of words) {
    const candidate = line ? `${line} ${word}` : word;
    if (ctx.measureText(candidate).width > maxWidth && line) {
      ctx.fillText(line, x, cursorY);
      line = word;
      cursorY += lineHeight;
    } else {
      line = candidate;
    }
  }
  if (line) ctx.fillText(line, x, cursorY);
  return cursorY + lineHeight;
}

function usd(value: number): string {
  return value.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

/** Render a branded 1080x1350 VeriGreen impact card PNG with a verification QR code. */
export async function renderImpactCardPng(data: ImpactCardData): Promise<Blob> {
  const P = VERIGREEN_CHART_PALETTE;
  const width = 1080;
  const height = 1350;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Canvas is not available in this browser.");
  const font = (weight: number, size: number) =>
    `${weight} ${size}px "Plus Jakarta Sans", Inter, system-ui, sans-serif`;

  ctx.fillStyle = P.surface50;
  ctx.fillRect(0, 0, width, height);

  ctx.fillStyle = P.forest950;
  ctx.fillRect(0, 0, width, 260);
  const logo = await loadImage("/brand/verigreen-mark-hex.jpg");
  if (logo) ctx.drawImage(logo, 72, 70, 112, 112);
  ctx.fillStyle = P.white;
  ctx.font = font(800, 64);
  ctx.fillText("VeriGreen", 210, 140);
  ctx.fillStyle = P.emerald500;
  ctx.font = font(600, 30);
  ctx.fillText("SDG 12 Impact Card | Proof locked in", 210, 190);

  ctx.fillStyle = P.forest950;
  ctx.font = font(800, 52);
  wrapText(
    ctx,
    data.countryName ? `Verified green credit in ${data.countryName}` : "Verified green credit",
    72,
    350,
    936,
    62,
  );

  const cardY = 440;
  const cardW = 450;
  const cardH = 220;
  const metrics: Array<{ label: string; value: string; color: string }> = [
    {
      label: "CO2e avoided per year (estimate)",
      value: `${data.tco2eAvoidedAnnual.toFixed(2)} t`,
      color: P.emerald700,
    },
    {
      label: "Green offer",
      value: data.principalUsd != null ? usd(data.principalUsd) : "Pending",
      color: P.forest950,
    },
    {
      label: "Resource efficiency",
      value: `${Math.round(data.greenScore)} / 100`,
      color: P.emerald700,
    },
    {
      label: "Interest saved over the term",
      value: data.interestSavedUsd != null ? usd(data.interestSavedUsd) : "Not applicable",
      color: P.forest950,
    },
  ];
  metrics.forEach((metric, idx) => {
    const col = idx % 2;
    const row = Math.floor(idx / 2);
    const x = 72 + col * (cardW + 36);
    const y = cardY + row * (cardH + 32);
    ctx.fillStyle = P.white;
    roundRect(ctx, x, y, cardW, cardH, 28);
    ctx.fill();
    ctx.strokeStyle = P.border200;
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = P.ink700;
    ctx.font = font(500, 28);
    wrapText(ctx, metric.label, x + 32, y + 62, cardW - 64, 34);
    ctx.fillStyle = metric.color;
    ctx.font = font(800, 64);
    ctx.fillText(metric.value, x + 32, y + 175, cardW - 64);
  });

  const qrY = 960;
  const qrCanvas = document.createElement("canvas");
  await QRCode.toCanvas(qrCanvas, data.qrPayload, {
    errorCorrectionLevel: "M",
    margin: 1,
    width: 280,
    color: { dark: P.forest950, light: `${VERIGREEN_CHART_PALETTE.white}FF` },
  });
  ctx.fillStyle = P.white;
  roundRect(ctx, 72, qrY, 312, 312, 24);
  ctx.fill();
  ctx.drawImage(qrCanvas, 88, qrY + 16, 280, 280);

  ctx.fillStyle = P.forest950;
  ctx.font = font(700, 34);
  ctx.fillText(`Z3: ${data.z3Status}   Skeptic: ${data.skepticVerdict}`, 420, qrY + 50);
  ctx.fillStyle = P.ink700;
  ctx.font = font(500, 26);
  let cursor = wrapText(
    ctx,
    data.verifyUrl
      ? "Scan to view this proof in the bank audit trail."
      : "Offline proof: the QR holds the record fingerprint, not a link.",
    420,
    qrY + 100,
    588,
    34,
  );
  ctx.font = `500 22px "JetBrains Mono", ui-monospace, monospace`;
  cursor = wrapText(
    ctx,
    `Record ${data.recordHash ? data.recordHash.slice(0, 24) : data.applicationId}`,
    420,
    cursor + 6,
    588,
    30,
  );
  ctx.font = font(500, 22);
  wrapText(
    ctx,
    data.dataSource === "live_proof" ? "Source: live proof" : "Source: offline estimate",
    420,
    cursor + 4,
    588,
    30,
  );

  ctx.fillStyle = P.ink600;
  ctx.font = font(500, 20);
  ctx.fillText(`Issued ${data.issuedAtIso.slice(0, 10)} | ${IMPACT_CARD_AUTHORS}`, 72, height - 36);

  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("Could not export the impact card image."));
    }, "image/png");
  });
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export type ShareOutcome = "shared_file" | "shared_link" | "downloaded" | "cancelled";

/** Share the PNG via the Web Share API when supported, else fall back to download. */
export async function shareImpactCard(data: ImpactCardData): Promise<ShareOutcome> {
  const blob = await renderImpactCardPng(data);
  const filename = `verigreen_impact_${data.applicationId}.png`;
  const file = new File([blob], filename, { type: "image/png" });
  const title = "My VeriGreen impact card";
  const text = `Verified green credit with an estimated ${data.tco2eAvoidedAnnual.toFixed(2)} t CO2e avoided per year.`;
  try {
    if (typeof navigator.canShare === "function" && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], title, text });
      return "shared_file";
    }
    if (typeof navigator.share === "function" && data.verifyUrl) {
      await navigator.share({ title, text, url: data.verifyUrl });
      return "shared_link";
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") return "cancelled";
  }
  downloadBlob(blob, filename);
  return "downloaded";
}
