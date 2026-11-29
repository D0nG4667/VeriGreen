import replaysSnapshotRaw from "./replays-snapshot.json";
import type {
  OntologyAskResponse,
  OntologyKPIItem,
  QuadrantsResponse,
  ReplayScenarioSummary,
  ReplayTraceResponse,
  SimulateResponse,
  SimulateTamperResponse,
  SovereignPoint,
} from "./schemas";
import sovereignsSnapshotRaw from "./sovereigns-snapshot.json";

const SOVEREIGNS_SNAPSHOT = sovereignsSnapshotRaw as SovereignPoint[];
const REPLAYS_SNAPSHOT = replaysSnapshotRaw as Record<string, ReplayTraceResponse>;

export interface CorporateBenchmarkRow {
  company_id: string;
  iso3: string;
  sector: string;
  altman_z: number;
  piotroski_f: number;
  sdg12_aligned: boolean;
  green_efficiency_score: number;
}

export const FALLBACK_CORPORATE_BENCHMARKS: readonly CorporateBenchmarkRow[] = [
  {
    company_id: "CORP-NGA-01",
    iso3: "NGA",
    sector: "Agro-Processing & Cold Chain",
    altman_z: 3.45,
    piotroski_f: 7,
    sdg12_aligned: true,
    green_efficiency_score: 81.2,
  },
  {
    company_id: "CORP-KEN-01",
    iso3: "KEN",
    sector: "Distributed Solar & Microgrids",
    altman_z: 3.82,
    piotroski_f: 8,
    sdg12_aligned: true,
    green_efficiency_score: 88.4,
  },
  {
    company_id: "CORP-ZAF-01",
    iso3: "ZAF",
    sector: "Heavy Metals & Foundry",
    altman_z: 2.15,
    piotroski_f: 5,
    sdg12_aligned: false,
    green_efficiency_score: 49.0,
  },
  {
    company_id: "CORP-GHA-01",
    iso3: "GHA",
    sector: "Circular Packaging & Recycling",
    altman_z: 3.21,
    piotroski_f: 7,
    sdg12_aligned: true,
    green_efficiency_score: 79.5,
  },
  {
    company_id: "CORP-MAR-01",
    iso3: "MAR",
    sector: "Renewable Textiles",
    altman_z: 3.1,
    piotroski_f: 6,
    sdg12_aligned: true,
    green_efficiency_score: 74.8,
  },
  {
    company_id: "CORP-EGY-01",
    iso3: "EGY",
    sector: "Petrochemicals & Cement",
    altman_z: 1.95,
    piotroski_f: 4,
    sdg12_aligned: false,
    green_efficiency_score: 44.3,
  },
  {
    company_id: "CORP-RWA-01",
    iso3: "RWA",
    sector: "Clean Logistics & EVs",
    altman_z: 3.58,
    piotroski_f: 7,
    sdg12_aligned: true,
    green_efficiency_score: 85.6,
  },
  {
    company_id: "CORP-BRA-01",
    iso3: "BRA",
    sector: "Sustainable Forestry & Pulp",
    altman_z: 3.64,
    piotroski_f: 8,
    sdg12_aligned: true,
    green_efficiency_score: 83.9,
  },
];

export const FALLBACK_QUADRANTS: QuadrantsResponse = {
  headline_kpis: {
    verified_sovereigns_count: 156,
    quarantined_sovereigns_count: 75,
    underserved_green_alpha_global_count: 37,
    underserved_green_alpha_africa_count: 18,
    africa_verified_count: 47,
    mean_africa_ember_gco2_per_kwh: 391.01,
    mean_africa_findex_account_pct: 48.93,
  },
  quadrant_counts_global: {
    underserved_green_alpha: 37,
    green_leaders: 41,
    brown_incumbents: 37,
    structural_priority: 41,
  },
  quadrant_counts_africa: {
    underserved_green_alpha: 18,
    green_leaders: 0,
    brown_incumbents: 4,
    structural_priority: 25,
  },
  latest_median_thresholds: {
    axis1_access: 53.53,
    axis2_efficiency: 60.02,
  },
  sovereigns: SOVEREIGNS_SNAPSHOT,
};

export const FALLBACK_REPLAY_TRACES: Record<string, ReplayTraceResponse> = REPLAYS_SNAPSHOT;

export const FALLBACK_REPLAY_SUMMARIES: ReplayScenarioSummary[] = Object.values(
  FALLBACK_REPLAY_TRACES,
).map((trace) => ({
  replay_id: trace.replay_id,
  title: trace.title,
  country_iso3: trace.country_iso3,
  outcome_label: trace.outcome_label,
  final_decision: trace.final_decision,
  z3_status: trace.z3_status,
  skeptic_verdict: trace.skeptic_verdict,
  green_rate_discount_bps: trace.green_rate_discount_bps,
}));

export const FALLBACK_SIMULATION: SimulateResponse = {
  region: "Africa",
  country_iso3: null,
  eligible_markets_count: 24,
  underserved_alpha_markets_count: 18,
  msmes_banked_projected: 10000,
  capital_deployed_usd: 25000000,
  capital_shifted_to_alpha_usd: 18750000,
  energy_mwh_displaced_annual: 43000.0,
  co2e_tonnes_avoided_annual: 8007.21,
  material_intensity_reduction_pct: 8.29,
  weighted_ember_gco2_per_kwh: 186.21,
  estimated_borrower_interest_saved_usd: 625000.0,
};

export const FALLBACK_ONTOLOGY_KPIS: OntologyKPIItem[] = [
  {
    kpi_id: "kpi_africa_underserved_green_alpha_top10",
    name: "Top 10 Verified African Underserved Green Alpha Sovereigns",
    term_id: "underserved_green_alpha",
    description:
      "Ranks verified African sovereigns with complete dual-axis evidence that fall into Underserved Green Alpha.",
    tables: ["country_latest_quadrant"],
    grain_note: "Sovereign ISO-3 latest verified panel; never presented as firm smart-meter data.",
    sql: "SELECT iso3, country_name, ROUND(CAST(axis1_financial_access_score AS NUMERIC), 2) AS axis1_financial_access_score, ROUND(CAST(axis2_resource_efficiency_score AS NUMERIC), 2) AS axis2_resource_efficiency_score, ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh FROM country_latest_quadrant WHERE is_africa = TRUE AND has_complete_dual_axis_evidence = TRUE AND quadrant_id = 'underserved_green_alpha' ORDER BY axis2_resource_efficiency_score DESC, iso3 ASC LIMIT 10",
  },
  {
    kpi_id: "kpi_global_quadrant_distribution",
    name: "Verified Global Capital Quadrant Distribution",
    term_id: "quadrant_distribution",
    description: "Counts verified sovereign economies across the 4 MECE quadrants.",
    tables: ["country_latest_quadrant"],
    grain_note: "Verified sovereign ISO-3 aggregates after MECE quarantine separation.",
    sql: "SELECT quadrant_id, COUNT(*) AS sovereign_count, ROUND(CAST(AVG(axis1_financial_access_score) AS NUMERIC), 2) AS mean_access_score, ROUND(CAST(AVG(axis2_resource_efficiency_score) AS NUMERIC), 2) AS mean_efficiency_score FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = TRUE GROUP BY quadrant_id ORDER BY sovereign_count DESC, quadrant_id ASC LIMIT 100",
  },
  {
    kpi_id: "kpi_quarantined_sovereign_audit",
    name: "MECE Quarantined Sovereign Defect Audit",
    term_id: "mece_quarantine",
    description: "Audits sovereign rows excluded due to missing evidence or outlier anomalies.",
    tables: ["country_latest_quadrant"],
    grain_note: "Sovereign quarantine partition preserving strict MECE conservation.",
    sql: "SELECT mece_bucket_id, COUNT(*) AS sovereign_count FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = FALSE GROUP BY mece_bucket_id ORDER BY sovereign_count DESC, mece_bucket_id ASC LIMIT 100",
  },
  {
    kpi_id: "kpi_corporate_sdg12_sector_benchmark",
    name: "Corporate SDG 12 Alignment & Credit Readiness by Sector",
    term_id: "corporate_sdg12_alignment",
    description: "Summarizes corporate Altman Z-score and SDG 12 alignment by sector.",
    tables: ["corporate_sdg12_credit"],
    grain_note:
      "Corporate borrower benchmark grain (8 illustrative seeded sector rows until gated Kaggle corporate_esg_sdg12.csv drop-in is provided).",
    sql: "SELECT sector, COUNT(*) AS firm_count, ROUND(CAST(100.0 * SUM(CASE WHEN sdg12_aligned = TRUE THEN 1 ELSE 0 END) / COUNT(*) AS NUMERIC), 2) AS sdg12_aligned_pct, ROUND(CAST(AVG(altman_z) AS NUMERIC), 2) AS mean_altman_z, ROUND(CAST(AVG(green_efficiency_score) AS NUMERIC), 2) AS mean_green_score FROM corporate_sdg12_credit GROUP BY sector ORDER BY mean_green_score DESC, sector ASC LIMIT 100",
  },
  {
    kpi_id: "kpi_rea_ledger_disbursement_integrity",
    name: "REA Hash-Chained Ledger Event Integrity",
    term_id: "rea_ledger_integrity",
    description: "Aggregates immutable transitions stored in the SHA-256 REA event ledger.",
    tables: ["rea_events"],
    grain_note: "Event-level cryptographic audit grain across all underwriting runs.",
    sql: "SELECT event_type, COUNT(*) AS event_count FROM rea_events GROUP BY event_type ORDER BY event_count DESC, event_type ASC LIMIT 100",
  },
  {
    kpi_id: "kpi_ember_unep_carbon_intensity_leaders",
    name: "Lowest Grid Carbon Intensity African Sovereigns (Ember + UNEP)",
    term_id: "ember_unep_intensity",
    description: "Lists verified African sovereigns with cleanest Ember gCO2/kWh grids.",
    tables: ["country_latest_quadrant"],
    grain_note: "National Ember grid factor and UNEP DMC intensity averages (macro grain).",
    sql: "SELECT iso3, country_name, ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh, ROUND(CAST(ext_unep_dmc_per_gdp AS NUMERIC), 2) AS ext_unep_dmc_per_gdp, quadrant_id FROM country_latest_quadrant WHERE is_africa = TRUE AND has_complete_dual_axis_evidence = TRUE AND ext_ember_gco2_per_kwh IS NOT NULL ORDER BY ext_ember_gco2_per_kwh ASC, iso3 ASC LIMIT 10",
  },
];

const AFRICA_ALPHA_TOP10_ROWS = SOVEREIGNS_SNAPSHOT.filter(
  (s) =>
    s.is_africa &&
    s.has_complete_dual_axis_evidence &&
    s.quadrant_id === "underserved_green_alpha" &&
    s.axis2_resource_efficiency_score != null,
)
  .sort(
    (a, b) =>
      (b.axis2_resource_efficiency_score ?? 0) - (a.axis2_resource_efficiency_score ?? 0) ||
      a.iso3.localeCompare(b.iso3),
  )
  .slice(0, 10)
  .map((s) => ({
    iso3: s.iso3,
    country_name: s.country_name,
    axis1_financial_access_score: Number((s.axis1_financial_access_score ?? 0).toFixed(2)),
    axis2_resource_efficiency_score: Number((s.axis2_resource_efficiency_score ?? 0).toFixed(2)),
    ext_ember_gco2_per_kwh:
      s.ext_ember_gco2_per_kwh != null ? Number(s.ext_ember_gco2_per_kwh.toFixed(2)) : null,
  }));

export const FALLBACK_ONTOLOGY_ANSWER: OntologyAskResponse = {
  question: "Show top 10 verified Underserved Green Alpha African sovereigns",
  answerable: true,
  status: "ANSWERED",
  answer_summary: `Identified ${AFRICA_ALPHA_TOP10_ROWS.length} top verified Underserved Green Alpha African sovereigns (top 3: ${AFRICA_ALPHA_TOP10_ROWS.slice(
    0,
    3,
  )
    .map((r) => r.country_name)
    .join(", ")}).`,
  certified_kpi_id: "kpi_africa_underserved_green_alpha_top10",
  sql_query: FALLBACK_ONTOLOGY_KPIS[0]?.sql ?? "",
  result_sha256: "64b7adec4175b4850013b959691094888c4813df23044e91964a59ffe243c5d6",
  evidence_call_id: "ontology:kpi_africa_underserved_green_alpha_top10:64b7adec4175",
  row_count: AFRICA_ALPHA_TOP10_ROWS.length,
  truncated: false,
  rows: AFRICA_ALPHA_TOP10_ROWS,
  source_mode: "certified_sql_fallback",
};

export const FALLBACK_TAMPER: SimulateTamperResponse = {
  tampered: true,
  target_event_id: 2,
  chain_valid: false,
  checked_count: 5,
  corrupted_event_id: 2,
  reason: "SHA-256 record_hash mismatch detected at event_id=2",
  live_ledger_intact: true,
};
