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
  if (rounded === 0) return 0;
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
  if (principalUsd < 0) throw new Error("principalUsd must be non-negative.");
  if (discountBps < 0) throw new Error("discountBps must be non-negative.");
  if (discountBps > baseRateBps) throw new Error("discountBps cannot exceed baseRateBps.");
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

function annualGridKwh(
  monthlyEnergySpendUsd: number,
  tariff: number,
  monthlyGridKwh?: number | null,
): number {
  if (monthlyGridKwh != null && monthlyGridKwh > 0) return monthlyGridKwh * 12;
  if (tariff > 0 && monthlyEnergySpendUsd > 0) return (monthlyEnergySpendUsd * 12) / tariff;
  return 0;
}

export function estimateSdg12Impact(args: {
  countryIso3: string;
  monthlyEnergySpendUsd: number;
  claimedSolarSharePct: number;
  emberGco2PerKwh: number | null | undefined;
  unitTariffUsd?: number;
  monthlyGridKwh?: number | null;
  baselineEnergySpendUsd?: number | null;
  baselineSolarSharePct?: number | null;
  baselineMonthlyGridKwh?: number | null;
}): Sdg12ImpactParity {
  const iso3 = args.countryIso3.trim().toUpperCase().slice(0, 3);
  const tariff = args.unitTariffUsd ?? DEFAULT_UNIT_TARIFF_USD;
  let annualGrid = annualGridKwh(args.monthlyEnergySpendUsd, tariff, args.monthlyGridKwh);
  const share = Math.min(
    Math.max(args.claimedSolarSharePct, 0) / 100,
    MAX_SOLAR_SHARE_FOR_DISPLACEMENT,
  );
  let kwhDisplaced: number;
  if (args.baselineEnergySpendUsd != null && args.baselineSolarSharePct != null) {
    const baseGrid = annualGridKwh(
      args.baselineEnergySpendUsd,
      tariff,
      args.baselineMonthlyGridKwh,
    );
    const baseShare = Math.min(
      Math.max(args.baselineSolarSharePct, 0) / 100,
      MAX_SOLAR_SHARE_FOR_DISPLACEMENT,
    );
    const conservedTotal = baseGrid > 0 ? baseGrid / (1 - baseShare) : 0;
    const scaledGrid =
      args.baselineEnergySpendUsd > 0
        ? baseGrid * (args.monthlyEnergySpendUsd / args.baselineEnergySpendUsd)
        : annualGrid;
    annualGrid = baseGrid > 0 ? Math.min(annualGrid, scaledGrid) : annualGrid;
    const efficiencySaved = Math.max(0, baseGrid - annualGrid);
    kwhDisplaced = Math.min(
      conservedTotal,
      Math.max(conservedTotal * share, conservedTotal * baseShare + efficiencySaved),
    );
  } else {
    kwhDisplaced = (annualGrid * share) / (1 - share);
  }
  const factor =
    args.emberGco2PerKwh != null &&
    Number.isFinite(args.emberGco2PerKwh) &&
    args.emberGco2PerKwh >= 0
      ? args.emberGco2PerKwh
      : null;
  const tco2e = factor != null ? (kwhDisplaced * factor) / 1_000_000 : 0;
  const note =
    factor == null
      ? `Estimate only: no verified Ember grid factor for ${iso3}, so avoided CO2e is reported as 0 rather than assumed.`
      : `Estimate: solar kWh displacing grid power x ${iso3} Ember grid factor (${roundHalfUp(factor)} gCO2/kWh). Solar share capped at 90%.`;
  return {
    country_iso3: iso3,
    method_id: IMPACT_METHOD_ID,
    is_estimate: true,
    annual_grid_kwh: roundHalfUp(annualGrid),
    kwh_displaced_annual: roundHalfUp(kwhDisplaced),
    tco2e_avoided_annual: roundHalfUp(tco2e, 3),
    grid_factor_gco2_per_kwh: factor != null ? roundHalfUp(factor) : null,
    grid_factor_source_id: factor != null ? "ember_country" : "unavailable",
    method_note: note,
  };
}

export interface GreenSwitchParity {
  switch_id: string;
  industry_isic: string;
  title: string;
  subtitle: string;
  solar_share_delta_pct: number;
  energy_spend_delta_pct: number;
  diesel_delta_pct: number;
  green_score_delta: number;
}

export const GREEN_SWITCH_CATALOG: readonly GreenSwitchParity[] = [
  {
    switch_id: "cold_offpeak_shift",
    industry_isic: "C10_AGRO_COLDCHAIN",
    title: "Shift peak cold-room load",
    subtitle: "Run it off-peak",
    solar_share_delta_pct: 8.0,
    energy_spend_delta_pct: -0.12,
    diesel_delta_pct: -0.2,
    green_score_delta: 4.5,
  },
  {
    switch_id: "cold_solar_water_pump",
    industry_isic: "C10_AGRO_COLDCHAIN",
    title: "Add a solar water pump",
    subtitle: "Cuts diesel use",
    solar_share_delta_pct: 15.0,
    energy_spend_delta_pct: -0.15,
    diesel_delta_pct: -0.75,
    green_score_delta: 7.5,
  },
  {
    switch_id: "cold_door_seals",
    industry_isic: "C10_AGRO_COLDCHAIN",
    title: "Fix cold-room door seals",
    subtitle: "Less cooling waste",
    solar_share_delta_pct: 4.0,
    energy_spend_delta_pct: -0.1,
    diesel_delta_pct: -0.1,
    green_score_delta: 4.0,
  },
  {
    switch_id: "kiosk_led_retrofits",
    industry_isic: "G47_SOLAR_KIOSK",
    title: "Swap to DC LED lighting",
    subtitle: "Cuts evening draw",
    solar_share_delta_pct: 10.0,
    energy_spend_delta_pct: -0.14,
    diesel_delta_pct: -0.3,
    green_score_delta: 5.0,
  },
  {
    switch_id: "kiosk_battery_limiter",
    industry_isic: "G47_SOLAR_KIOSK",
    title: "Add battery charge limiter",
    subtitle: "Protects solar storage",
    solar_share_delta_pct: 14.0,
    energy_spend_delta_pct: -0.16,
    diesel_delta_pct: -0.65,
    green_score_delta: 7.0,
  },
  {
    switch_id: "kiosk_midday_charging",
    industry_isic: "G47_SOLAR_KIOSK",
    title: "Shift charging to midday",
    subtitle: "Uses peak solar",
    solar_share_delta_pct: 8.0,
    energy_spend_delta_pct: -0.08,
    diesel_delta_pct: -0.25,
    green_score_delta: 4.0,
  },
  {
    switch_id: "agro_solar_dryer",
    industry_isic: "A01_AGRO_PROCESSING",
    title: "Pre-dry crop on solar racks",
    subtitle: "Cuts burner fuel",
    solar_share_delta_pct: 14.0,
    energy_spend_delta_pct: -0.16,
    diesel_delta_pct: -0.6,
    green_score_delta: 7.0,
  },
  {
    switch_id: "agro_motor_vfd",
    industry_isic: "A01_AGRO_PROCESSING",
    title: "Add soft-start motor drive",
    subtitle: "Lowers peak draw",
    solar_share_delta_pct: 6.0,
    energy_spend_delta_pct: -0.12,
    diesel_delta_pct: -0.2,
    green_score_delta: 4.5,
  },
  {
    switch_id: "agro_husk_briquettes",
    industry_isic: "A01_AGRO_PROCESSING",
    title: "Reuse husk fuel over diesel",
    subtitle: "Turns waste into heat",
    solar_share_delta_pct: 12.0,
    energy_spend_delta_pct: -0.18,
    diesel_delta_pct: -0.7,
    green_score_delta: 6.5,
  },
];

export function resolveSwitchIndustry(industryIsic: string): string {
  const norm = industryIsic.trim().toUpperCase();
  if (GREEN_SWITCH_CATALOG.some((sw) => sw.industry_isic === norm)) return norm;
  if (norm.startsWith("G47")) return "G47_SOLAR_KIOSK";
  if (norm.startsWith("A01")) return "A01_AGRO_PROCESSING";
  return "C10_AGRO_COLDCHAIN";
}

export function switchesForIndustry(industryIsic: string): GreenSwitchParity[] {
  const canonical = resolveSwitchIndustry(industryIsic);
  return GREEN_SWITCH_CATALOG.filter((sw) => sw.industry_isic === canonical);
}

export function applyGreenSwitches(args: {
  industryIsic: string;
  switchIds: readonly string[];
  claimedSolarSharePct: number;
  energySpendUsd: number;
  dieselReceiptsUsd: number;
}) {
  const canonical = resolveSwitchIndustry(args.industryIsic);
  const catalog = switchesForIndustry(canonical);
  const validIds = new Set(catalog.map((sw) => sw.switch_id));
  for (const sid of args.switchIds) {
    if (!validIds.has(sid)) {
      throw new Error(`Unknown green switch for ${canonical}: ${sid}`);
    }
  }
  const requested = new Set(args.switchIds);
  const ordered = catalog.filter((sw) => requested.has(sw.switch_id));
  let solar = args.claimedSolarSharePct;
  let spendMult = 1.0;
  let dieselMult = 1.0;
  let scoreDelta = 0.0;
  for (const sw of ordered) {
    solar += sw.solar_share_delta_pct;
    spendMult *= 1.0 + sw.energy_spend_delta_pct;
    dieselMult *= 1.0 + sw.diesel_delta_pct;
    scoreDelta += sw.green_score_delta;
  }
  return {
    industry_isic: canonical,
    selected_switch_ids: ordered.map((sw) => sw.switch_id),
    claimed_solar_share_pct: roundHalfUp(Math.min(100, Math.max(0, solar)), 2),
    energy_spend_usd: roundHalfUp(Math.max(0, args.energySpendUsd * Math.max(0.15, spendMult)), 2),
    diesel_receipts_usd: roundHalfUp(
      Math.max(0, args.dieselReceiptsUsd * Math.max(0, dieselMult)),
      2,
    ),
    green_score_delta: roundHalfUp(Math.min(20, scoreDelta), 2),
  };
}

const COVENANT_REMEDIATION_MAP: Readonly<Record<string, string>> = {
  RULE_SKEPTIC_PROOF_SURVIVED:
    "Submit original unaltered utility bill and consistent energy receipts.",
  RULE_MAX_DSR_40_PCT:
    "Reduce requested loan principal or extend tenure so monthly debt service stays at or below 40% of verified revenue.",
  RULE_SDG12_MIN_GREEN_SCORE_55:
    "Document verified clean-energy or material-efficiency shift to reach at least 55/100.",
  RULE_MAX_ENERGY_INTENSITY_25_PCT:
    "Verify lower diesel/grid expenditure or higher verified turnover so energy intensity stays at or below 25%.",
  RULE_MAX_LOAN_3X_MONTHLY_REV:
    "Cap requested working-capital facility at 3.0x verified monthly revenue.",
  RULE_MIN_BANK_SPREAD_FLOOR:
    "Ensure base rate minus green discount preserves bank cost of funds plus minimum spread.",
};

export function buildCovenantRemediation(violatedCovenants: readonly string[]): string[] {
  return violatedCovenants.map(
    (ruleId) => COVENANT_REMEDIATION_MAP[ruleId] ?? `Resolve rule check: ${ruleId}.`,
  );
}

const EDITING_SOFTWARE_MARKERS: readonly string[] = [
  "adobe photoshop",
  "photoshop",
  "gimp",
  "canva",
  "lightroom",
  "picsart",
  "snapseed",
  "pixelmator",
];

/** Browser mirror of bill_extractor.has_editing_software_signature for offline SK_TEMPORAL parity. */
export function hasEditingSoftwareSignature(bytes: Uint8Array): boolean {
  const sliceLen = 262_144;
  const head = bytes.subarray(0, Math.min(bytes.length, sliceLen));
  const tail =
    bytes.length > sliceLen ? bytes.subarray(bytes.length - sliceLen) : new Uint8Array(0);
  const decoder = new TextDecoder("latin1");
  const sample = `${decoder.decode(head)} ${decoder.decode(tail)}`.toLowerCase();
  const compact = sample.replace(/\0/g, "");
  return EDITING_SOFTWARE_MARKERS.some(
    (marker) => sample.includes(marker) || compact.includes(marker),
  );
}
