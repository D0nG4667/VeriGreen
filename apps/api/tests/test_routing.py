"""Segregated cognitive/routing boundary checks for cross-model and guard isolation."""

from __future__ import annotations

from verigreen_api.config import get_settings
from verigreen_guards.content_filter import check_evidence_coverage


def test_cross_model_separation_and_coverage_routing() -> None:
    settings = get_settings()
    assert settings.investigator_model != settings.skeptic_model
    ok, missing = check_evidence_coverage(["utility_bill"], loan_tier="micro")
    assert ok is False
    assert missing == ["cashflow_3m"]
