import assert from "node:assert/strict";
import { test } from "node:test";
import { computeOfferTerms, estimateSdg12Impact, roundHalfUp } from "../src/lib/domain-parity.ts";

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
