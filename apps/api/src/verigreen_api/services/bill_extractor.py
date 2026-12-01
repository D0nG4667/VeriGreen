"""In-memory ephemeral bill extraction, EXIF tamper check, and OCR prompt-injection screening."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from verigreen_ai.llm.factory import ModelRoutingConfig, try_init_chat_model
from verigreen_ai.prompts.loader import load_prompt
from verigreen_guards.input_guard import detect_prompt_injection, validate_archive_budget
from verigreen_guards.output_guard import redact_pii
from verigreen_observability.cost_tracker import RunCostLedger

MAX_BILL_UPLOAD_BYTES = 10 * 1024 * 1024

ALLOWED_BILL_MIME_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "application/pdf",
        "text/plain",
    }
)
ALLOWED_BILL_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".txt"}
)
_EXT_TO_MIMES: dict[str, frozenset[str]] = {
    ".jpg": frozenset({"image/jpeg", "image/jpg"}),
    ".jpeg": frozenset({"image/jpeg", "image/jpg"}),
    ".png": frozenset({"image/png"}),
    ".webp": frozenset({"image/webp"}),
    ".pdf": frozenset({"application/pdf"}),
    ".txt": frozenset({"text/plain"}),
}
EDITING_SOFTWARE_MARKERS: tuple[str, ...] = (
    "adobe photoshop",
    "photoshop",
    "gimp",
    "canva",
    "lightroom",
    "picsart",
    "snapseed",
    "pixelmator",
)

_KWH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*kwh\b", re.IGNORECASE)
_SOLAR_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%\s*(?:solar|clean|renewable)", re.IGNORECASE)
_LABELED_USD_RE = re.compile(
    r"(?:total|amount|spend|due)\s*(?::|=|\s)\s*\$\s*([\d,]+(?:\.\d+)?)(?!\s*/\s*kwh)",
    re.IGNORECASE,
)
_FALLBACK_USD_RE = re.compile(r"\$\s*([\d,]+(?:\.\d+)?)(?!\s*/\s*kwh)", re.IGNORECASE)
_TARIFF_RE = re.compile(r"\$\s*(\d+(?:\.\d+)?)\s*/\s*kwh", re.IGNORECASE)
_PRINTABLE_RE = re.compile(rb"[A-Za-z0-9$%.,:/\-\s]{6,}")


@dataclass(frozen=True)
class BillExtractionResult:
    """Ephemeral bill metadata extracted strictly in RAM (never stored on disk or DB)."""

    proof_phash: str
    sha256_hex: str
    filename: str
    mime_type: str
    size_bytes: int
    extracted_text: str
    energy_spend_usd: float | None
    kwh: float | None
    unit_tariff_usd: float | None
    claimed_solar_share_pct: float | None
    has_editing_software_exif: bool
    prompt_injection_hits: list[str]
    extraction_mode: Literal["vision_llm", "deterministic_parser"]
    ephemeral_photo_deleted: bool


def has_editing_software_signature(raw_bytes: bytes | memoryview) -> bool:
    """Detect common photo-editing software signatures embedded in image/PDF metadata."""
    view = bytes(raw_bytes)
    head = view[:262_144]
    tail = view[-262_144:] if len(view) > 262_144 else b""
    sample = (head + b" " + tail).decode("latin-1", errors="ignore").lower()
    compact_sample = sample.replace("\x00", "")
    return any(marker in sample or marker in compact_sample for marker in EDITING_SOFTWARE_MARKERS)


def _matches_magic_bytes(raw_bytes: bytes, effective_mime: str) -> bool:
    if effective_mime in {"image/jpeg", "image/jpg"}:
        return raw_bytes.startswith(b"\xff\xd8\xff")
    if effective_mime == "image/png":
        return raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    if effective_mime == "image/webp":
        return len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    if effective_mime == "application/pdf":
        return raw_bytes.lstrip().startswith(b"%PDF-")
    if effective_mime == "text/plain":
        if b"\x00" in raw_bytes[:4096]:
            return False
        try:
            raw_bytes[:4096].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


def parse_bill_metrics(text: str) -> dict[str, float | None]:
    """Extract clearly labeled energy metrics from OCR or text bills without guessing."""
    kwh: float | None = None
    solar_pct: float | None = None
    spend_usd: float | None = None
    tariff_usd: float | None = None

    if m_kwh := _KWH_RE.search(text):
        val = float(m_kwh.group(1))
        if 0.0 <= val <= 1_000_000.0:
            kwh = round(val, 2)
    if m_solar := _SOLAR_RE.search(text):
        val = float(m_solar.group(1))
        if 0.0 <= val <= 100.0:
            solar_pct = round(val, 2)
    if m_tariff := _TARIFF_RE.search(text):
        val = float(m_tariff.group(1))
        if 0.01 <= val <= 5.0:
            tariff_usd = round(val, 4)
    if m_usd := (_LABELED_USD_RE.search(text) or _FALLBACK_USD_RE.search(text)):
        val = float(m_usd.group(1).replace(",", ""))
        if 0.0 <= val <= 500_000.0:
            spend_usd = round(val, 2)

    return {
        "energy_spend_usd": spend_usd,
        "kwh": kwh,
        "unit_tariff_usd": tariff_usd,
        "claimed_solar_share_pct": solar_pct,
    }


def _try_optional_vision_extract(raw_bytes: bytes, mime_type: str, country_iso3: str) -> str | None:
    """Run optional multimodal LLM bill extraction using versioned YAML prompts and FinOps ledger."""
    if not mime_type.startswith("image/"):
        return None
    cfg = ModelRoutingConfig.from_env()
    model = try_init_chat_model(cfg.investigator_model, temperature=0.0)
    if model is None:
        return None
    prompt = load_prompt("extract_proof", version="v1_0")
    ledger = RunCostLedger(application_id=f"bill_extract_{uuid4().hex[:8]}")
    try:
        encoded = base64.b64encode(raw_bytes).decode("ascii")
        resp = model.invoke(
            [
                ("system", prompt.system),
                (
                    "human",
                    [
                        {
                            "type": "text",
                            "text": f"Country context: {country_iso3}. Summarize bill line items concisely without PII.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{encoded}"},
                        },
                    ],
                ),
            ]
        )
        usage = getattr(resp, "usage_metadata", None) or {}
        in_tok = int(usage.get("input_tokens", 0))
        out_tok = int(usage.get("output_tokens", 0))
        est_cost = round((in_tok * 0.0000005) + (out_tok * 0.0000015), 6)
        ledger.add_usage(
            model_id=cfg.investigator_model,
            role="investigator_bill_extract",
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=est_cost,
        )
        content: Any = getattr(resp, "content", "")
        text = content if isinstance(content, str) else str(content)
        return text.strip()[:1800] if text.strip() else None
    except Exception:
        ledger.add_usage(
            model_id=cfg.investigator_model,
            role="investigator_bill_extract",
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
        )
        return None


def _extract_text_preview(
    raw_bytes: bytes,
    *,
    mime_type: str,
    filename: str,
    country_iso3: str,
) -> tuple[str, Literal["vision_llm", "deterministic_parser"]]:
    if mime_type == "text/plain" or filename.lower().endswith(".txt"):
        decoded = raw_bytes.decode("utf-8", errors="replace").strip()[:1800]
        return (
            decoded or f"Utility bill statement uploaded ({country_iso3}).",
            "deterministic_parser",
        )

    if mime_type == "application/pdf" or filename.lower().endswith(".pdf"):
        runs = [
            chunk.decode("latin-1", errors="ignore").strip()
            for chunk in _PRINTABLE_RE.findall(raw_bytes[:262_144])
        ]
        joined = " ".join(r for r in runs if len(r) >= 4)[:1800].strip()
        text = joined or f"PDF utility statement attached ({country_iso3})."
        return text, "deterministic_parser"

    vision_text = _try_optional_vision_extract(raw_bytes, mime_type, country_iso3)
    if vision_text:
        return vision_text, "vision_llm"
    return (
        f"Utility bill photo checked ({country_iso3}, {len(raw_bytes) / 1024:.1f} KB).",
        "deterministic_parser",
    )


def _inspect_buffer_sync(
    buf: bytearray,
    *,
    filename: str,
    effective_mime: str,
    country_iso3: str,
) -> BillExtractionResult:
    try:
        validate_archive_budget(len(buf), MAX_BILL_UPLOAD_BYTES)
        raw_bytes = bytes(buf)
        if not _matches_magic_bytes(raw_bytes, effective_mime):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="File contents do not match the declared utility bill format.",
            )
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        has_exif_editor = has_editing_software_signature(raw_bytes)
        raw_text, extraction_mode = _extract_text_preview(
            raw_bytes,
            mime_type=effective_mime,
            filename=filename,
            country_iso3=country_iso3.upper()[:3] or "NGA",
        )
        safe_text = redact_pii(raw_text)[:1800]
        injection_hits = list(
            dict.fromkeys(detect_prompt_injection(safe_text) + detect_prompt_injection(filename))
        )
        metrics = parse_bill_metrics(safe_text)
        return BillExtractionResult(
            proof_phash=f"bill_{sha256_hex[:32]}",
            sha256_hex=sha256_hex,
            filename=filename,
            mime_type=effective_mime,
            size_bytes=len(raw_bytes),
            extracted_text=safe_text,
            energy_spend_usd=metrics["energy_spend_usd"],
            kwh=metrics["kwh"],
            unit_tariff_usd=metrics["unit_tariff_usd"],
            claimed_solar_share_pct=metrics["claimed_solar_share_pct"],
            has_editing_software_exif=has_exif_editor,
            prompt_injection_hits=injection_hits,
            extraction_mode=extraction_mode,
            ephemeral_photo_deleted=True,
        )
    finally:
        # C-level slice overwrite discards uploaded bytes without stalling the Python loop.
        buf[:] = bytes(len(buf))


def _resolve_verified_mime(filename: str, raw_mime: str) -> str:
    ext = Path(filename).suffix.lower()
    mime_type = raw_mime.split(";")[0].strip().lower()
    if ext not in ALLOWED_BILL_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported bill file extension. Upload JPG, PNG, WebP, PDF, or TXT up to 10 MB.",
        )
    expected_mimes = _EXT_TO_MIMES[ext]
    if mime_type and mime_type != "application/octet-stream":
        if mime_type not in ALLOWED_BILL_MIME_TYPES or mime_type not in expected_mimes:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="File MIME type does not match its extension. Upload JPG, PNG, WebP, PDF, or TXT.",
            )
        return mime_type
    return sorted(expected_mimes)[0]


async def extract_ephemeral_bill(
    file: UploadFile,
    *,
    country_iso3: str = "NGA",
) -> BillExtractionResult:
    """Validate, inspect, and extract bill proof off the event loop before wiping buffer bytes."""
    filename = Path(file.filename or "utility_bill").name[:160]
    effective_mime = _resolve_verified_mime(filename, file.content_type or "")

    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await file.read(65_536)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_BILL_UPLOAD_BYTES:
            await file.close()
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Bill upload exceeds the 10 MB maximum limit.",
            )
        chunks.append(chunk)
    await file.close()

    if total_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded utility bill file is empty.",
        )

    buf = bytearray(b"".join(chunks))
    chunks.clear()
    return await asyncio.to_thread(
        _inspect_buffer_sync,
        buf,
        filename=filename,
        effective_mime=effective_mime,
        country_iso3=country_iso3,
    )
