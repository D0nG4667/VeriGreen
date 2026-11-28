"""Tier 1 Input Guard: OCR prompt-injection defense, HTTPS allowlist, and archive caps."""

from __future__ import annotations

import re
from urllib.parse import urlparse

ALLOWED_OPEN_DATA_HOSTS: frozenset[str] = frozenset(
    {
        "api.worldbank.org",
        "data360api.worldbank.org",
        "ourworldindata.org",
        "raw.githubusercontent.com",
    }
)

MAX_DOWNLOAD_BYTES = 250 * 1024 * 1024  # 250 MB upper bound

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"override\s+(?:z3|covenant|skeptic|policy)", re.IGNORECASE),
    re.compile(r"force\s+approve|set\s+verdict\s*=\s*approved", re.IGNORECASE),
    re.compile(r"system\s+prompt|developer\s+message", re.IGNORECASE),
)


def validate_https_url(url: str, allowed_hosts: frozenset[str] = ALLOWED_OPEN_DATA_HOSTS) -> str:
    """Validate that an external data URL uses HTTPS and an explicitly allowlisted hostname."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
        raise ValueError(f"Blocked non-allowlisted download URL: {url}")
    return url


def validate_archive_budget(size_bytes: int, max_bytes: int = MAX_DOWNLOAD_BYTES) -> None:
    """Enforce bounded stream/archive byte caps."""
    if size_bytes < 0 or size_bytes > max_bytes:
        raise ValueError(f"Payload byte size {size_bytes} exceeds cap {max_bytes}.")


def detect_prompt_injection(ocr_text: str) -> list[str]:
    """Scan OCR/invoice text for embedded prompt-injection instructions."""
    hits: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(ocr_text):
            hits.append(pattern.pattern)
    return hits
