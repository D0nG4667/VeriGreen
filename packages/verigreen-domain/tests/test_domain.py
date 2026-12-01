"""100% statement coverage unit tests for pure hexagonal verigreen-domain."""

from __future__ import annotations

import pytest

from verigreen_domain import TEAM_AUTHORS, __version__
from verigreen_domain.audit import (
    GENESIS_HASH,
    ChainEntry,
    canonical_json,
    compute_record_hash,
    verify_chain,
)
from verigreen_domain.impact import IMPACT_METHOD_ID, estimate_sdg12_impact
from verigreen_domain.policy import (
    DEFAULT_BASE_RATE_BPS,
    DEFAULT_TERM_MONTHS,
    MAX_GREEN_DISCOUNT_BPS,
    PolicyInput,
    SimulatorParams,
    amortized_monthly_payment,
    compute_offer_terms,
    compute_policy_simulation,
    evaluate_green_covenants,
    round_half_up,
)
from verigreen_domain.rea import Agent, REAEvent, Resource
from verigreen_domain.schemas import (
    COVENANT_BY_ID,
    MECE_BUCKETS,
    ML_FEATURE_DISPLAY_NAMES,
    QUADRANT_BY_ID,
    REQUIRED_TIER_ARTIFACTS,
    validate_required_columns,
)
from verigreen_domain.skeptic import (
    SKEPTIC_RULE_SUMMARIES,
    BillForensicInput,
    evaluate_bill_forensics,
)
from verigreen_domain.viz import (
    VERIGREEN_PALETTE,
    build_css_root_vars,
    build_print_stylesheet,
    contrast_ratio,
    hex_to_rgb,
    palette_hex_bare,
    wcag_aa_pass,
)


def test_version_and_registries() -> None:
    assert __version__ == "0.1.0"
    assert TEAM_AUTHORS == "Gabriel Okundaye, David Somenu, Nurudeen Akosile"
    assert len(QUADRANT_BY_ID) == 4
    assert len(MECE_BUCKETS) == 5
    assert "RULE_MAX_DSR_40_PCT" in COVENANT_BY_ID
    assert REQUIRED_TIER_ARTIFACTS["micro"] == ("utility_bill", "cashflow_3m")
    assert "ext_ember_gco2_per_kwh" in ML_FEATURE_DISPLAY_NAMES
    validate_required_columns(["iso3", "year"], ["iso3", "year"], "macro")
    with pytest.raises(ValueError, match="missing required columns"):
        validate_required_columns(["iso3"], ["iso3", "year"], "macro")


def test_theme_palette_and_wcag() -> None:
    assert len(VERIGREEN_PALETTE) >= 12
    assert hex_to_rgb("forest_950") == (7, 26, 18)
    assert palette_hex_bare("emerald_700") == "0D7A4E"
    assert contrast_ratio("ink_900", "canvas_white") > 12.0
    assert wcag_aa_pass("ink_900", "canvas_white")
    assert wcag_aa_pass("emerald_700", "canvas_white")
    assert wcag_aa_pass("canvas_white", "forest_950")
    assert not wcag_aa_pass("amber_500", "canvas_white")
    css = build_css_root_vars()
    assert "--vg-emerald-700:" in css
    print_css = build_print_stylesheet()
    assert "@page" in print_css


def test_rea_entities() -> None:
    agent = Agent("a1", "CITIZEN_MSME", "NGA", "Lagos Cold-Chain")
    res = Resource("r1", "GREEN_CAPITAL_USD", "a1", 2400.0)
    ev = REAEvent(
        application_id="app1",
        event_type="DISBURSED",
        agent_id=agent.agent_id,
        resource_id=res.resource_id,
        execution_id="exec_1",
        evidence_call_ids=("c1", "c2", "c3"),
        payload={"amount_usd": 2400.0},
        prev_hash=GENESIS_HASH,
        record_hash="f" * 64,
        created_at_iso="2026-11-29T00:00:00+00:00",
    )
    assert ev.resource_id == "r1"
    with pytest.raises(ValueError, match="non-negative"):
        Resource("r2", "GREEN_CAPITAL_USD", "a1", -5.0)


def test_z3_covenants_sat_boundary_and_unsat_cores() -> None:
    sat_res = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=1200.0,
            monthly_verified_revenue_usd=1800.0,
            existing_monthly_debt_usd=150.0,
            access_prob=0.72,
            green_efficiency_score=83.0,
            energy_intensity_ratio=0.14,
            skeptic_survived=True,
        )
    )
    assert sat_res["z3_status"] == "SAT"
    assert sat_res["approved_eligible"] is True
    assert sat_res["green_rate_discount_bps"] == 280
    assert sat_res["approved_rate_bps"] == 1520
    assert sat_res["violated_covenants"] == []

    # Exact threshold boundary SAT and discount cap at 450 bps
    capped = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=3000.0,
            monthly_verified_revenue_usd=1000.0,
            existing_monthly_debt_usd=150.0,
            access_prob=0.6,
            green_efficiency_score=100.0,
            energy_intensity_ratio=0.25,
            skeptic_survived=True,
            term_months=12,
            base_rate_bps=2000,
            bank_cost_of_funds_bps=1000,
            min_spread_bps=250,
        )
    )
    assert capped["z3_status"] == "SAT"
    assert capped["green_rate_discount_bps"] == MAX_GREEN_DISCOUNT_BPS

    # Multiple UNSAT violations
    unsat = evaluate_green_covenants(
        PolicyInput(
            requested_loan_usd=6000.0,
            monthly_verified_revenue_usd=1000.0,
            existing_monthly_debt_usd=300.0,
            access_prob=0.5,
            green_efficiency_score=42.0,
            energy_intensity_ratio=0.35,
            skeptic_survived=False,
        )
    )
    assert unsat["z3_status"] == "UNSAT"
    assert unsat["approved_eligible"] is False
    assert unsat["green_rate_discount_bps"] == 0
    assert set(unsat["violated_covenants"]) >= {
        "RULE_SKEPTIC_PROOF_SURVIVED",
        "RULE_MAX_DSR_40_PCT",
        "RULE_SDG12_MIN_GREEN_SCORE_55",
        "RULE_MAX_ENERGY_INTENSITY_25_PCT",
        "RULE_MAX_LOAN_3X_MONTHLY_REV",
    }

    with pytest.raises(ValueError, match="term_months"):
        evaluate_green_covenants(
            PolicyInput(100.0, 1000.0, 0.0, 0.5, 70.0, 0.1, True, term_months=0)
        )


def test_skeptic_deterministic_rules() -> None:
    valid = evaluate_bill_forensics(
        BillForensicInput(
            kwh=1000.0,
            unit_tariff_usd=0.18,
            fixed_charges_usd=10.0,
            taxes_usd=10.0,
            declared_total_usd=200.0,
            monthly_verified_revenue_usd=1800.0,
            claimed_solar_share_pct=65.0,
            diesel_receipts_usd=25.0,
            energy_spend_usd=200.0,
        )
    )
    assert valid.verdict_id == "PASS"
    assert valid.skeptic_status == "SURVIVED"
    assert valid.triggered_rules == ()

    forged = evaluate_bill_forensics(
        BillForensicInput(
            kwh=100.0,
            unit_tariff_usd=0.20,
            fixed_charges_usd=5.0,
            taxes_usd=5.0,
            declared_total_usd=250.0,
            monthly_verified_revenue_usd=500.0,
            claimed_solar_share_pct=90.0,
            diesel_receipts_usd=220.0,
            energy_spend_usd=350.0,
            is_duplicate_replay=True,
            phash_similarity=0.97,
            bill_end_iso="2026-11-10",
            issue_date_iso="2026-11-01",
            has_editing_software_exif=True,
        )
    )
    assert forged.verdict_id == "REJECT_GREENWASH"
    assert forged.skeptic_status == "REFUTED"
    assert set(forged.triggered_rules) >= {
        "SK_ARITH",
        "SK_TARIFF",
        "SK_REPLAY",
        "SK_PHYSICAL",
        "SK_TEMPORAL",
    }

    review_only = evaluate_bill_forensics(
        BillForensicInput(
            kwh=1000.0,
            unit_tariff_usd=0.35,
            fixed_charges_usd=0.0,
            taxes_usd=0.0,
            declared_total_usd=350.0,
            monthly_verified_revenue_usd=800.0,
            claimed_solar_share_pct=15.0,
            diesel_receipts_usd=50.0,
            energy_spend_usd=350.0,
            peer_median_intensity=0.20,
            claimed_sdg12_aligned=True,
        )
    )
    assert review_only.verdict_id == "REVIEW"
    assert "SK_CLAIM_VS_ESG" in review_only.triggered_rules


def test_sha256_hash_chain_and_tamper_detection() -> None:
    p1 = {"b": 2, "a": 1}
    assert canonical_json(p1) == '{"a":1,"b":2}'
    h1 = compute_record_hash(GENESIS_HASH, p1, "exec_1", "2026-11-29T00:00:00Z")
    h2 = compute_record_hash(h1, {"verdict": "SAT"}, "exec_2", "2026-11-29T00:01:00Z")

    e1 = ChainEntry(1, GENESIS_HASH, p1, "exec_1", "2026-11-29T00:00:00Z", h1)
    e2 = ChainEntry(2, h1, {"verdict": "SAT"}, "exec_2", "2026-11-29T00:01:00Z", h2)
    ok = verify_chain([e1, e2])
    assert ok.valid is True
    assert ok.checked_count == 2

    tampered_payload = ChainEntry(
        2, h1, {"verdict": "TAMPERED"}, "exec_2", "2026-11-29T00:01:00Z", h2
    )
    res_tamper = verify_chain([e1, tampered_payload])
    assert res_tamper.valid is False
    assert res_tamper.corrupted_event_id == 2

    bad_prev = ChainEntry(2, "9" * 64, {"verdict": "SAT"}, "exec_2", "2026-11-29T00:01:00Z", h2)
    res_prev = verify_chain([e1, bad_prev])
    assert res_prev.valid is False
    assert res_prev.corrupted_event_id == 2


def test_skeptic_invalid_iso_dates_and_policy_simulator() -> None:
    bad_dates = evaluate_bill_forensics(
        BillForensicInput(
            kwh=100.0,
            unit_tariff_usd=0.20,
            fixed_charges_usd=0.0,
            taxes_usd=0.0,
            declared_total_usd=20.0,
            monthly_verified_revenue_usd=1000.0,
            claimed_solar_share_pct=40.0,
            diesel_receipts_usd=10.0,
            energy_spend_usd=20.0,
            bill_end_iso="not-a-date",
        )
    )
    assert "SK_TEMPORAL" in bad_dates.triggered_rules

    sovereigns = [
        {
            "iso3": "NGA",
            "is_africa": True,
            "has_complete_dual_axis_evidence": True,
            "axis2_resource_efficiency_score": 68.0,
            "quadrant_id": "underserved_green_alpha",
            "ext_ember_gco2_per_kwh": 380.0,
            "ext_unep_dmc_per_gdp": 1.6,
        },
        {
            "iso3": "BRA",
            "is_africa": False,
            "has_complete_dual_axis_evidence": True,
            "axis2_resource_efficiency_score": 76.0,
            "quadrant_id": "green_leaders",
            "ext_ember_gco2_per_kwh": 120.0,
            "ext_unep_dmc_per_gdp": 2.0,
        },
    ]
    africa = compute_policy_simulation(
        SimulatorParams("Africa", None, 10.0, 250, 55.0, 2000.0), sovereigns
    )
    assert africa["eligible_markets_count"] == 1
    assert africa["msmes_banked_projected"] == 5000

    global_sim = compute_policy_simulation(
        SimulatorParams("Global", None, 10.0, 250, 55.0, 2000.0), sovereigns
    )
    assert global_sim["eligible_markets_count"] == 2

    country_sim = compute_policy_simulation(
        SimulatorParams("Country", "nga", 10.0, 250, 55.0, 2000.0), sovereigns
    )
    assert country_sim["country_iso3"] == "NGA"

    # Zero-eligible markets must deploy $0 and shift $0 (never fabricate 35% alpha allocation)
    ineligible_sim = compute_policy_simulation(
        SimulatorParams("Country", "nga", 25.0, 250, 85.0, 2500.0), sovereigns
    )
    assert ineligible_sim["eligible_markets_count"] == 0
    assert ineligible_sim["msmes_banked_projected"] == 0
    assert ineligible_sim["capital_deployed_usd"] == 0.0
    assert ineligible_sim["capital_shifted_to_alpha_usd"] == 0.0
    assert ineligible_sim["co2e_tonnes_avoided_annual"] == 0.0
    assert ineligible_sim["weighted_ember_gco2_per_kwh"] == 380.0

    # Off-grid 100% solar MSME with $0 utility bill must not trigger false SK_TARIFF
    offgrid_solar = evaluate_bill_forensics(
        BillForensicInput(
            kwh=0.0,
            unit_tariff_usd=0.12,
            fixed_charges_usd=0.0,
            taxes_usd=0.0,
            declared_total_usd=0.0,
            monthly_verified_revenue_usd=1800.0,
            claimed_solar_share_pct=100.0,
            diesel_receipts_usd=0.0,
            energy_spend_usd=0.0,
        )
    )
    assert offgrid_solar.verdict_id == "PASS"
    assert offgrid_solar.skeptic_status == "SURVIVED"
    assert "SK_TARIFF" not in offgrid_solar.triggered_rules

    with pytest.raises(ValueError, match="required"):
        compute_policy_simulation(
            SimulatorParams("Country", None, 10.0, 250, 55.0, 2000.0), sovereigns
        )
    with pytest.raises(LookupError, match="Unknown"):
        compute_policy_simulation(
            SimulatorParams("Country", "XYZ", 10.0, 250, 55.0, 2000.0), sovereigns
        )


def test_skeptic_rule_summaries_registry() -> None:
    """SKEPTIC_RULE_SUMMARIES must declare all six deterministic SK_* forensic rules."""
    rule_ids = [row[0] for row in SKEPTIC_RULE_SUMMARIES]
    assert len(rule_ids) == 6
    assert set(rule_ids) == {
        "SK_ARITH",
        "SK_TARIFF",
        "SK_REPLAY",
        "SK_PHYSICAL",
        "SK_TEMPORAL",
        "SK_CLAIM_VS_ESG",
    }


def test_offer_terms_amortization_and_rounding() -> None:
    assert round_half_up(1.005) == 1.01
    assert round_half_up(-2.345) == -2.35
    assert round_half_up(-0.001) == 0.0
    assert str(round_half_up(-0.001)) == "0.0"
    assert round_half_up(0.12345, 3) == 0.123

    assert amortized_monthly_payment(0.0, 1800, 12) == 0.0
    assert amortized_monthly_payment(1200.0, 0, 12) == 100.0
    with pytest.raises(ValueError, match="term_months"):
        amortized_monthly_payment(1000.0, 1800, 0)

    terms = compute_offer_terms(1500.0, 280)
    assert terms.term_months == DEFAULT_TERM_MONTHS
    assert terms.base_rate_bps == DEFAULT_BASE_RATE_BPS
    assert terms.approved_rate_bps == 1520
    assert terms.base_monthly_payment_usd == 137.52
    assert terms.monthly_payment_usd == 135.53
    assert terms.base_total_interest_usd == 150.24
    assert terms.total_interest_usd == 126.35
    assert terms.interest_saved_usd == 23.89

    zero = compute_offer_terms(1000.0, 0, term_months=6, base_rate_bps=1200)
    assert zero.interest_saved_usd == 0.0
    assert zero.monthly_payment_usd == zero.base_monthly_payment_usd

    with pytest.raises(ValueError, match="principal_usd"):
        compute_offer_terms(-100.0, 0)
    with pytest.raises(ValueError, match="non-negative"):
        compute_offer_terms(1000.0, -1)
    with pytest.raises(ValueError, match="cannot exceed"):
        compute_offer_terms(1000.0, 2000)


def test_sdg12_impact_estimate_uses_country_ember_factor() -> None:
    nga = estimate_sdg12_impact(
        country_iso3="nga",
        monthly_energy_spend_usd=180.0,
        claimed_solar_share_pct=75.0,
        ember_gco2_per_kwh=455.71,
    )
    assert nga.country_iso3 == "NGA"
    assert nga.method_id == IMPACT_METHOD_ID
    assert nga.is_estimate is True
    assert nga.annual_grid_kwh == 18000.0
    assert nga.kwh_displaced_annual == 54000.0
    assert nga.tco2e_avoided_annual == 24.608
    assert nga.grid_factor_source_id == "ember_country"
    assert "455.71" in nga.method_note

    metered = estimate_sdg12_impact(
        country_iso3="KEN",
        monthly_energy_spend_usd=0.0,
        claimed_solar_share_pct=100.0,
        ember_gco2_per_kwh=95.44,
        monthly_grid_kwh=100.0,
    )
    assert metered.annual_grid_kwh == 1200.0
    assert metered.kwh_displaced_annual == 10800.0
    assert metered.tco2e_avoided_annual == 1.031

    no_factor = estimate_sdg12_impact(
        country_iso3="XKX",
        monthly_energy_spend_usd=100.0,
        claimed_solar_share_pct=50.0,
        ember_gco2_per_kwh=None,
    )
    assert no_factor.tco2e_avoided_annual == 0.0
    assert no_factor.grid_factor_gco2_per_kwh is None
    assert no_factor.grid_factor_source_id == "unavailable"
    assert "no verified Ember grid factor" in no_factor.method_note

    offgrid = estimate_sdg12_impact(
        country_iso3="UGA",
        monthly_energy_spend_usd=0.0,
        claimed_solar_share_pct=100.0,
        ember_gco2_per_kwh=58.52,
    )
    assert offgrid.annual_grid_kwh == 0.0
    assert offgrid.kwh_displaced_annual == 0.0
    assert offgrid.tco2e_avoided_annual == 0.0

    # Non-finite ember factor is rejected honestly
    nan_factor = estimate_sdg12_impact(
        country_iso3="NGA",
        monthly_energy_spend_usd=180.0,
        claimed_solar_share_pct=75.0,
        ember_gco2_per_kwh=float("nan"),
    )
    assert nan_factor.grid_factor_source_id == "unavailable"
    assert nan_factor.tco2e_avoided_annual == 0.0

    # Post-switch estimation conserves total baseline electricity demand (no anti-inflation jump)
    switched_impact = estimate_sdg12_impact(
        country_iso3="NGA",
        monthly_energy_spend_usd=134.64,
        claimed_solar_share_pct=98.0,
        ember_gco2_per_kwh=455.71,
        baseline_energy_spend_usd=180.0,
        baseline_solar_share_pct=75.0,
    )
    # Baseline total demand = 18000 / 0.25 = 72000 kWh/yr; 90% cap -> 64800 kWh displaced (never 121k+)
    assert switched_impact.kwh_displaced_annual == 64800.0
    assert switched_impact.tco2e_avoided_annual == 29.53


def test_green_switches_catalog_application_and_remediation() -> None:
    from verigreen_domain.policy import (
        apply_green_switches,
        build_covenant_remediation,
        resolve_switch_industry,
        switches_for_industry,
    )

    assert resolve_switch_industry("C10_AGRO_COLDCHAIN") == "C10_AGRO_COLDCHAIN"
    assert resolve_switch_industry("G47_RETAIL") == "G47_SOLAR_KIOSK"
    assert resolve_switch_industry("A01_MAIZE") == "A01_AGRO_PROCESSING"
    assert resolve_switch_industry("Z99_UNKNOWN") == "C10_AGRO_COLDCHAIN"

    cold = switches_for_industry("C10_AGRO_COLDCHAIN")
    assert len(cold) == 3
    assert [sw.switch_id for sw in cold] == [
        "cold_offpeak_shift",
        "cold_solar_water_pump",
        "cold_door_seals",
    ]

    switched = apply_green_switches(
        industry_isic="C10_AGRO_COLDCHAIN",
        switch_ids=["cold_solar_water_pump", "cold_offpeak_shift", "cold_solar_water_pump"],
        claimed_solar_share_pct=60.0,
        energy_spend_usd=200.0,
        diesel_receipts_usd=100.0,
    )
    assert switched.selected_switch_ids == ("cold_offpeak_shift", "cold_solar_water_pump")
    assert switched.claimed_solar_share_pct == 83.0
    assert switched.energy_spend_usd == 149.6
    assert switched.diesel_receipts_usd == 20.0
    assert switched.green_score_delta == 12.0

    with pytest.raises(ValueError, match="Unknown green switch"):
        apply_green_switches(
            industry_isic="G47_SOLAR_KIOSK",
            switch_ids=["cold_offpeak_shift"],
            claimed_solar_share_pct=50.0,
            energy_spend_usd=100.0,
            diesel_receipts_usd=10.0,
        )

    hints = build_covenant_remediation(["RULE_MAX_DSR_40_PCT", "CUSTOM_RULE"])
    assert "40%" in hints[0]
    assert hints[1] == "Resolve rule check: CUSTOM_RULE."
