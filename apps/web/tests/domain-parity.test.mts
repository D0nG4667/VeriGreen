import assert from "node:assert/strict";
import { test } from "node:test";
import {
  applyGreenSwitches,
  buildCovenantRemediation,
  computeOfferTerms,
  estimateSdg12Impact,
  hasEditingSoftwareSignature,
  resolveSwitchIndustry,
  roundHalfUp,
  switchesForIndustry,
} from "../src/lib/domain-parity.ts";

// Expected values are produced by packages/verigreen-domain (policy/offer.py, impact/sdg12.py).
test("offer terms match verigreen-domain to the cent", () => {
  const terms = computeOfferTerms(1500, 280);
  assert.equal(terms.approved_rate_bps, 1520);
  assert.equal(terms.base_monthly_payment_usd, 137.52);
  assert.equal(terms.monthly_payment_usd, 135.53);
  assert.equal(terms.base_total_interest_usd, 150.24);
  assert.equal(terms.total_interest_usd, 126.35);
  assert.equal(terms.interest_saved_usd, 23.89);
});

test("half-up rounding matches the Python domain helper", () => {
  assert.equal(roundHalfUp(1.005), 1.01);
  assert.equal(roundHalfUp(-2.345), -2.35);
  assert.equal(roundHalfUp(0.12345, 3), 0.123);
});

test("SDG 12 estimate matches verigreen-domain with the country Ember factor", () => {
  const nga = estimateSdg12Impact({
    countryIso3: "nga",
    monthlyEnergySpendUsd: 180,
    claimedSolarSharePct: 75,
    emberGco2PerKwh: 455.71,
  });
  assert.equal(nga.annual_grid_kwh, 18000);
  assert.equal(nga.kwh_displaced_annual, 54000);
  assert.equal(nga.tco2e_avoided_annual, 24.608);
  assert.equal(nga.grid_factor_source_id, "ember_country");

  const metered = estimateSdg12Impact({
    countryIso3: "KEN",
    monthlyEnergySpendUsd: 0,
    claimedSolarSharePct: 100,
    emberGco2PerKwh: 95.44,
    monthlyGridKwh: 100,
  });
  assert.equal(metered.kwh_displaced_annual, 10800);
  assert.equal(metered.tco2e_avoided_annual, 1.031);

  const missing = estimateSdg12Impact({
    countryIso3: "XKX",
    monthlyEnergySpendUsd: 100,
    claimedSolarSharePct: 50,
    emberGco2PerKwh: null,
  });
  assert.equal(missing.tco2e_avoided_annual, 0);
  assert.equal(missing.grid_factor_source_id, "unavailable");
});

test("green switch catalog and deltas match verigreen-domain policy/switches.py", () => {
  assert.equal(resolveSwitchIndustry("G47_RETAIL"), "G47_SOLAR_KIOSK");
  assert.equal(resolveSwitchIndustry("A01_MAIZE"), "A01_AGRO_PROCESSING");
  assert.equal(resolveSwitchIndustry("UNKNOWN"), "C10_AGRO_COLDCHAIN");

  const cold = switchesForIndustry("C10_AGRO_COLDCHAIN");
  assert.equal(cold.length, 3);
  const switched = applyGreenSwitches({
    industryIsic: "C10_AGRO_COLDCHAIN",
    switchIds: ["cold_solar_water_pump", "cold_offpeak_shift", "cold_solar_water_pump"],
    claimedSolarSharePct: 60,
    energySpendUsd: 200,
    dieselReceiptsUsd: 100,
  });
  assert.deepEqual(switched.selected_switch_ids, ["cold_offpeak_shift", "cold_solar_water_pump"]);
  assert.equal(switched.claimed_solar_share_pct, 83);
  assert.equal(switched.energy_spend_usd, 149.6);
  assert.equal(switched.diesel_receipts_usd, 20);
  assert.equal(switched.green_score_delta, 12);

  assert.throws(() =>
    applyGreenSwitches({
      industryIsic: "G47_SOLAR_KIOSK",
      switchIds: ["cold_offpeak_shift"],
      claimedSolarSharePct: 50,
      energySpendUsd: 100,
      dieselReceiptsUsd: 10,
    }),
  );

  const hints = buildCovenantRemediation(["RULE_MAX_DSR_40_PCT"]);
  assert.ok(hints[0]?.includes("40%"));

  assert.equal(Object.is(roundHalfUp(-0.001), 0), true);
  assert.throws(() => computeOfferTerms(-100, 0));
  assert.throws(() => computeOfferTerms(1000, -1));
  assert.throws(() => computeOfferTerms(1000, 2000));

  const switchedImpact = estimateSdg12Impact({
    countryIso3: "NGA",
    monthlyEnergySpendUsd: 134.64,
    claimedSolarSharePct: 98,
    emberGco2PerKwh: 455.71,
    baselineEnergySpendUsd: 180,
    baselineSolarSharePct: 75,
  });
  assert.equal(switchedImpact.kwh_displaced_annual, 64800);
  assert.equal(switchedImpact.tco2e_avoided_annual, 29.53);

  assert.equal(
    hasEditingSoftwareSignature(new TextEncoder().encode("tEXtSoftwareAdobe Photoshop CC")),
    true,
  );
  assert.equal(
    hasEditingSoftwareSignature(new TextEncoder().encode("IKEDP clean solar meter receipt")),
    false,
  );
});
