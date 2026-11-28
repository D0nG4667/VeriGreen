"""Tier 2 Content Filter: Phase 4 MISSING_EVIDENCE coverage-gap & citation validator."""

from __future__ import annotations

from collections.abc import Iterable

from verigreen_domain.schemas import REQUIRED_TIER_ARTIFACTS


def check_evidence_coverage(
    submitted_artifacts: Iterable[str],
    loan_tier: str = "micro",
) -> tuple[bool, list[str]]:
    """Return (is_complete, missing_artifacts) for the requested loan tier."""
    required = REQUIRED_TIER_ARTIFACTS.get(loan_tier, REQUIRED_TIER_ARTIFACTS["micro"])
    submitted = set(submitted_artifacts)
    missing = sorted(item for item in required if item not in submitted)
    return (len(missing) == 0), missing
