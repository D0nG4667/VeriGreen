"""Tier 3 Output Guard: PII detection and redaction for LangSmith traces and memos."""

from __future__ import annotations

import re

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    (
        "PHONE",
        re.compile(
            r"(?:(?<!\w)\+\d{1,3}[-.\s]?(?:\(?\d{2,4}\)?[-.\s]?){1,3}\d{3,6}\b"
            r"|\b(?:\(?\d{3}\)?[-.\s]?){2}\d{4}\b)"
        ),
    ),
    ("GOV_ID", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
)


def contains_pii(text: str) -> bool:
    """Return True if text contains unredacted email, phone, or ID strings."""
    return any(pattern.search(text) for _, pattern in PII_PATTERNS)


def redact_pii(text: str) -> str:
    """Redact emails, phone numbers, and government IDs prior to trace export."""
    cleaned = text
    for label, pattern in PII_PATTERNS:
        cleaned = pattern.sub(f"[REDACTED_{label}]", cleaned)
    return cleaned
