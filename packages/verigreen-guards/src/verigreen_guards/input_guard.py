"""Tier 1 Input Guard: OCR prompt-injection defense, HTTPS allowlist, and archive caps."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Any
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

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")


def _normalize_for_scan(text: str) -> str:
    """Strip zero-width obfuscation and collapse whitespace before pattern matching."""
    normalized = unicodedata.normalize("NFKC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", normalized)
    return re.sub(r"\s+", " ", cleaned)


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
    """Scan normalized OCR/text strings for embedded prompt-injection instructions."""
    if not ocr_text:
        return []
    candidate = _normalize_for_scan(ocr_text)
    hits: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(candidate):
            hits.append(pattern.pattern)
    return hits


def scan_application_text_fields(payload: Mapping[str, Any]) -> list[str]:
    """Scan OCR and free-text application fields (industry, identifiers, notes) for injection."""
    fields_to_check = (
        "ocr_text",
        "industry_isic",
        "proof_phash",
        "agent_id",
        "country_iso3",
        "notes",
    )
    hits: list[str] = []
    for field_name in fields_to_check:
        val = payload.get(field_name)
        if isinstance(val, str) and val.strip():
            hits.extend(detect_prompt_injection(val))
    return list(dict.fromkeys(hits))
