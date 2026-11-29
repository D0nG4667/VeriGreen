/**
 * Browser mirror of verigreen-domain offer and SDG 12 math (policy/offer.py, impact/sdg12.py).
 * Used ONLY by the offline parity engine; live mode always consumes FastAPI results.
 * Rounding is half-up on both sides so offline and live values match to the cent.
 */

export const DEFAULT_TERM_MONTHS = 12;
export const DEFAULT_BASE_RATE_BPS = 1800;
export const DEFAULT_UNIT_TARIFF_USD = 0.12;
export const MAX_SOLAR_SHARE_FOR_DISPLACEMENT = 0.9;
export const IMPACT_METHOD_ID = "solar_grid_displacement_v1";

export interface OfferTermsParity {
  principal_usd: number;
  term_months: number;
  base_rate_bps: number;
  green_rate_discount_bps: number;
  approved_rate_bps: number;
  base_monthly_payment_usd: number;
  monthly_payment_usd: number;
  base_total_interest_usd: number;
  total_interest_usd: number;
  interest_saved_usd: number;
}

export interface Sdg12ImpactParity {
  country_iso3: string;
  method_id: string;
  is_estimate: boolean;
  annual_grid_kwh: number;
  kwh_displaced_annual: number;
  tco2e_avoided_annual: number;
  grid_factor_gco2_per_kwh: number | null;
  grid_factor_source_id: "ember_country" | "unavailable";
  method_note: string;
}

export function roundHalfUp(value: number, digits = 2): number {
  const factor = 10 ** digits;
  const rounded = Math.floor(Math.abs(value) * factor + 0.5 + 1e-9) / factor;
  return value >= 0 ? rounded : -rounded;
}

export function amortizedMonthlyPayment(
  principalUsd: number,
  annualRateBps: number,
  termMonths: number,
): number {
  if (termMonths <= 0) throw new Error("termMonths must be positive.");
  if (principalUsd <= 0) return 0;
  const monthlyRate = annualRateBps / 10_000 / 12;
  if (monthlyRate === 0) return principalUsd / termMonths;
  const growth = (1 + monthlyRate) ** termMonths;
  return (principalUsd * monthlyRate * growth) / (growth - 1);
}

export function computeOfferTerms(
  principalUsd: number,
  discountBps: number,
  termMonths = DEFAULT_TERM_MONTHS,
  baseRateBps = DEFAULT_BASE_RATE_BPS,
): OfferTermsParity {
  const approvedRateBps = baseRateBps - discountBps;
  const basePayment = amortizedMonthlyPayment(principalUsd, baseRateBps, termMonths);
  const approvedPayment = amortizedMonthlyPayment(principalUsd, approvedRateBps, termMonths);
  const baseInterest = Math.max(0, basePayment * termMonths - principalUsd);
  const approvedInterest = Math.max(0, approvedPayment * termMonths - principalUsd);
  return {
    principal_usd: roundHalfUp(principalUsd),
    term_months: termMonths,
    base_rate_bps: baseRateBps,
    green_rate_discount_bps: discountBps,
    approved_rate_bps: approvedRateBps,
    base_monthly_payment_usd: roundHalfUp(basePayment),
    monthly_payment_usd: roundHalfUp(approvedPayment),
    base_total_interest_usd: roundHalfUp(baseInterest),
    total_interest_usd: roundHalfUp(approvedInterest),
    interest_saved_usd: roundHalfUp(baseInterest - approvedInterest),
  };
}

export function estimateSdg12Impact(args: {
  countryIso3: string;
  monthlyEnergySpendUsd: number;
  claimedSolarSharePct: number;
  emberGco2PerKwh: number | null | undefined;
  unitTariffUsd?: number;
  monthlyGridKwh?: number | null;
}): Sdg12ImpactParity {
  const iso3 = args.countryIso3.trim().toUpperCase().slice(0, 3);
  const tariff = args.unitTariffUsd ?? DEFAULT_UNIT_TARIFF_USD;
  let annualGridKwh = 0;
  if (args.monthlyGridKwh != null && args.monthlyGridKwh > 0) {
    annualGridKwh = args.monthlyGridKwh * 12;
  } else if (tariff > 0 && args.monthlyEnergySpendUsd > 0) {
    annualGridKwh = (args.monthlyEnergySpendUsd * 12) / tariff;
  }
  const share = Math.min(
    Math.max(args.claimedSolarSharePct, 0) / 100,
    MAX_SOLAR_SHARE_FOR_DISPLACEMENT,
  );
  const kwhDisplaced = (annualGridKwh * share) / (1 - share);
  const factor =
    args.emberGco2PerKwh != null && args.emberGco2PerKwh >= 0 ? args.emberGco2PerKwh : null;
  const tco2e = factor != null ? (kwhDisplaced * factor) / 1_000_000 : 0;
  const note =
    factor == null
      ? `Estimate only: no verified Ember grid factor for ${iso3}, so avoided CO2e is reported as 0 rather than assumed.`
      : `Estimate: solar kWh displacing grid power x ${iso3} Ember grid factor (${roundHalfUp(factor)} gCO2/kWh). Solar share capped at 90%.`;
  return {
    country_iso3: iso3,
    method_id: IMPACT_METHOD_ID,
    is_estimate: true,
    annual_grid_kwh: roundHalfUp(annualGridKwh),
    kwh_displaced_annual: roundHalfUp(kwhDisplaced),
    tco2e_avoided_annual: roundHalfUp(tco2e, 3),
    grid_factor_gco2_per_kwh: factor != null ? roundHalfUp(factor) : null,
    grid_factor_source_id: factor != null ? "ember_country" : "unavailable",
    method_note: note,
  };
}
