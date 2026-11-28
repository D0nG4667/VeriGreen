"""Bronze Layer ingestion: allowlisted HTTPS open data fetch, SHA-256 manifest, and 250-row Cloud samples."""

from __future__ import annotations

import hashlib
import io
import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from verigreen_guards.input_guard import validate_archive_budget, validate_https_url
from verigreen_pipeline.data.config import (
    GATED_DROPIN_SPECS,
    OPEN_CSV_SOURCES,
    WB_INDICATOR_SPECS,
    OpenCsvSource,
)

SAMPLE_ROW_LIMIT = 250
WB_START_YEAR = 2014
WB_END_YEAR = 2025


def sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 digest for raw byte payloads."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 digest for a file on disk."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def _http_get_bytes(url: str, timeout: int = 45, retries: int = 3) -> bytes:
    """Fetch HTTPS bytes over an allowlisted host with bounded size checks."""
    validate_https_url(url)
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VeriGreen/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = resp.read()
            validate_archive_budget(len(payload))
            return payload
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}")


def _write_sample_parquet(df: pl.DataFrame, sample_path: Path) -> int:
    """Persist a deterministic 250-row raw snapshot for offline/Cloud fallback."""
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot = df.head(SAMPLE_ROW_LIMIT)
    snapshot.write_parquet(sample_path)
    return snapshot.height


def _fetch_open_csv_source(source: OpenCsvSource, bronze_dir: Path, root: Path) -> dict[str, Any]:
    raw_bytes = _http_get_bytes(source.url, timeout=60)
    raw_path = bronze_dir / source.bronze_filename
    if source.projected_columns:
        df = pl.read_csv(
            io.BytesIO(raw_bytes),
            columns=list(source.projected_columns),
            infer_schema_length=5000,
            ignore_errors=True,
        )
        df.write_csv(raw_path)
    else:
        raw_path.write_bytes(raw_bytes)
        df = pl.read_csv(raw_path, infer_schema_length=5000, ignore_errors=True)

    sample_path = bronze_dir / source.sample_filename
    sample_rows = _write_sample_parquet(df, sample_path)
    return {
        "dataset_id": source.dataset_id,
        "source_url": source.url,
        "local_path": raw_path.relative_to(root).as_posix(),
        "sample_path": sample_path.relative_to(root).as_posix(),
        "analytical_grain": source.analytical_grain,
        "sha256": sha256_file(raw_path),
        "sample_sha256": sha256_file(sample_path),
        "size_bytes": raw_path.stat().st_size,
        "row_count": df.height,
        "sample_row_count": sample_rows,
        "ingested_utc": datetime.now(UTC).isoformat(),
        "status": "FETCHED_LIVE",
    }


def _fetch_world_bank_indicators(bronze_dir: Path, root: Path | None = None) -> dict[str, Any]:
    """Fetch World Bank Findex, IMF FAS mirror, and WDI macro series via API v2."""
    records: list[dict[str, Any]] = []
    source_urls: list[str] = []

    for spec in WB_INDICATOR_SPECS:
        page = 1
        total_pages = 1
        while page <= total_pages:
            url = (
                f"https://api.worldbank.org/v2/country/all/indicator/{spec.indicator_code}"
                f"?format=json&per_page=20000&date={WB_START_YEAR}:{WB_END_YEAR}&page={page}"
            )
            if page == 1:
                source_urls.append(url)
            raw = _http_get_bytes(url, timeout=45)
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, list) or len(parsed) < 2 or not parsed[1]:
                break
            meta = parsed[0] or {}
            total_pages = int(meta.get("pages", 1))
            for item in parsed[1]:
                iso3 = str(item.get("countryiso3code") or "").strip().upper()
                year_str = str(item.get("date") or "").strip()
                if not iso3 or not year_str.isdigit():
                    continue
                val = item.get("value")
                country_obj = item.get("country") or {}
                records.append(
                    {
                        "iso3": iso3,
                        "country_name": str(country_obj.get("value") or "").strip(),
                        "year": int(year_str),
                        "indicator_code": spec.indicator_code,
                        "column_name": spec.column_name,
                        "source_family": spec.source_family,
                        "value": float(val) if val is not None else None,
                    }
                )
            page += 1

    df = pl.DataFrame(
        records,
        schema={
            "iso3": pl.String,
            "country_name": pl.String,
            "year": pl.Int32,
            "indicator_code": pl.String,
            "column_name": pl.String,
            "source_family": pl.String,
            "value": pl.Float64,
        },
    )
    raw_path = bronze_dir / "wb_macro_indicators.csv"
    df.write_csv(raw_path)
    sample_path = bronze_dir / "sample_wb_macro_indicators.parquet"
    sample_rows = _write_sample_parquet(df, sample_path)
    rel_base = root or bronze_dir.parents[1]
    return {
        "dataset_id": "wb_macro_indicators",
        "source_url": source_urls[0] if source_urls else "",
        "indicator_count": len(WB_INDICATOR_SPECS),
        "local_path": raw_path.relative_to(rel_base).as_posix(),
        "sample_path": sample_path.relative_to(rel_base).as_posix(),
        "analytical_grain": "country_year",
        "sha256": sha256_file(raw_path),
        "sample_sha256": sha256_file(sample_path),
        "size_bytes": raw_path.stat().st_size,
        "row_count": df.height,
        "sample_row_count": sample_rows,
        "ingested_utc": datetime.now(UTC).isoformat(),
        "status": "FETCHED_LIVE",
    }


def inspect_gated_dropins(bronze_dir: Path, root: Path | None = None) -> list[dict[str, Any]]:
    """Audit manually placed gated Track 2 CSVs without fabricating missing files."""
    rel_base = root or bronze_dir.parents[1]
    results: list[dict[str, Any]] = []
    for spec in GATED_DROPIN_SPECS:
        candidate = bronze_dir / spec.bronze_filename
        expected_rel = candidate.relative_to(rel_base).as_posix()
        if candidate.is_file():
            df = pl.read_csv(candidate, infer_schema_length=2000, ignore_errors=True)
            results.append(
                {
                    "dataset_id": spec.dataset_id,
                    "expected_path": expected_rel,
                    "analytical_grain": spec.analytical_grain,
                    "purpose": spec.purpose,
                    "status": "PRESENT",
                    "row_count": df.height,
                    "sha256": sha256_file(candidate),
                }
            )
        else:
            results.append(
                {
                    "dataset_id": spec.dataset_id,
                    "expected_path": expected_rel,
                    "analytical_grain": spec.analytical_grain,
                    "purpose": spec.purpose,
                    "status": "AWAITING_MANUAL_DROPIN",
                    "row_count": 0,
                    "sha256": None,
                }
            )
    return results


def fetch_all_open_data(root: Path) -> dict[str, Any]:
    """Download all allowlisted open SDG 12 and macro inclusion datasets into data/bronze/."""
    bronze_dir = root / "data" / "bronze"
    bronze_dir.mkdir(parents=True, exist_ok=True)

    sources_manifest: list[dict[str, Any]] = []
    for source in OPEN_CSV_SOURCES:
        sources_manifest.append(_fetch_open_csv_source(source, bronze_dir, root))
    sources_manifest.append(_fetch_world_bank_indicators(bronze_dir, root))

    manifest = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(UTC).isoformat(),
        "open_sources": sources_manifest,
        "gated_dropins": inspect_gated_dropins(bronze_dir, root=root),
    }
    manifest_path = bronze_dir / "_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
