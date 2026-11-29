"""NVIDIA Auto Ontology MCP client (`langchain-mcp-adapters`) + verigreen_ontology_ro SQL fallback."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import threading
from collections.abc import Coroutine, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

import yaml
from sqlalchemy import create_engine, text

from verigreen_db.repositories import StoredREAEvent
from verigreen_db.seed_ontology import build_inmemory_sqlite_mirror
from verigreen_db.session import normalize_postgres_url
from verigreen_observability.logger import get_logger

_LOG = get_logger("verigreen.ontology")

DEFAULT_ONTOLOGY_YAML_REL = Path("docs/ontology/verigreen_ossie.yaml")
DEFAULT_MCP_URL = "http://auto-ontology-mcp:3003/mcp"
MAX_CERTIFIED_ROWS = 100

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|EXECUTE|PRAGMA|ATTACH|DETACH|INTO|PG_SLEEP|PG_READ_FILE|LO_IMPORT|DBLINK|QUERY_TO_XML)\b",
    re.IGNORECASE,
)
_LIMIT_RE = re.compile(r"\bLIMIT\s+(\d+)\b", re.IGNORECASE)

_UNANSWERABLE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(delete|drop|update|insert|truncate|alter|grant|revoke)\b|;\s*(?:delete|drop|select|update)",
            re.IGNORECASE,
        ),
        "Blocked write/mutation query: certified ontology role verigreen_ontology_ro permits strictly read-only SELECT queries.",
    ),
    (
        re.compile(
            r"\b(smart[-\s]?meter|live\s+meter|hourly\s+kwh|real[-\s]?time\s+factory|individual\s+facility\s+emission)\b",
            re.IGNORECASE,
        ),
        "Unanswerable at current grain: VeriGreen ontology stores Ember national grid averages (macro grain), not real-time facility smart-meter telemetry.",
    ),
    (
        re.compile(
            r"\b(2030|2035|2040|2050|predict\s+next\s+year|forecast\s+revenue)\b",
            re.IGNORECASE,
        ),
        "Unanswerable temporal scope: certified warehouse covers observed 2014-2025 panels and live REA ledger events.",
    ),
    (
        re.compile(
            r"\b(phone\s+number|email\s+address|home\s+address|ssn|passport\s+number|national\s+id)\b",
            re.IGNORECASE,
        ),
        "Refused PII query: borrower personal identifiers are excluded from the certified semantic layer.",
    ),
)


@dataclass(frozen=True)
class CertifiedKPI:
    """Certified SqlAttribute KPI specification parsed from Apache Ossie YAML."""

    kpi_id: str
    name: str
    description: str
    term_id: str
    tables: tuple[str, ...]
    sql: str
    grain_note: str
    keywords: tuple[str, ...]
    max_rows: int = MAX_CERTIFIED_ROWS


def assert_read_only_sql(sql: str, *, max_rows: int = MAX_CERTIFIED_ROWS) -> str:
    """Reject comments, non-SELECT, multi-statement, DDL SQL, or unbounded LIMITs."""
    capped_rows = min(max(1, int(max_rows)), MAX_CERTIFIED_ROWS)
    if "--" in sql or "/*" in sql or "*/" in sql:
        raise ValueError("SQL comments are prohibited in certified read-only queries.")
    cleaned = " ".join(sql.strip().split())
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if not cleaned:
        raise ValueError("SQL query must be non-empty.")
    if ";" in cleaned:
        raise ValueError("Multi-statement SQL is prohibited on verigreen_ontology_ro.")
    upper = cleaned.upper()
    if not (upper.startswith("SELECT ") or upper.startswith("WITH ")):
        raise ValueError("Only SELECT/WITH read-only queries are permitted.")
    if _FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("SQL contains prohibited write or DDL keywords.")
    limits = [int(m.group(1)) for m in _LIMIT_RE.finditer(cleaned)]
    if any(val > capped_rows or val <= 0 for val in limits):
        raise ValueError(f"Query LIMIT must be within 1..{capped_rows}.")
    if not re.search(r"\bLIMIT\s+\d+\s*$", cleaned, re.IGNORECASE):
        cleaned = f"{cleaned} LIMIT {capped_rows}"
    return cleaned


@lru_cache(maxsize=8)
def load_ossie_ontology(yaml_path: str) -> tuple[CertifiedKPI, ...]:
    """Load and validate all certified SqlAttributes from docs/ontology/verigreen_ossie.yaml."""
    path = Path(yaml_path)
    if not path.is_file():
        raise FileNotFoundError(f"Certified Ossie ontology YAML missing: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid YAML root in {path}")
    attrs = (
        raw.get("semantic_layer", {}).get("sql_attributes", {}).get("manual", [])
        if isinstance(raw.get("semantic_layer"), dict)
        else []
    )
    kpis: list[CertifiedKPI] = []
    for item in attrs:
        if not isinstance(item, dict):
            continue
        item_cap = min(max(1, int(item.get("max_rows", MAX_CERTIFIED_ROWS))), MAX_CERTIFIED_ROWS)
        sql_clean = assert_read_only_sql(str(item.get("sql", "")), max_rows=item_cap)
        kpis.append(
            CertifiedKPI(
                kpi_id=str(item["id"]),
                name=str(item.get("name", item["id"])),
                description=str(item.get("description", "")).strip(),
                term_id=str(item.get("term_id", "")),
                tables=tuple(str(t) for t in (item.get("tables") or ())),
                sql=sql_clean,
                grain_note=str(item.get("grain_note", "")).strip(),
                keywords=tuple(str(k).lower() for k in (item.get("keywords") or ())),
                max_rows=item_cap,
            )
        )
    if len(kpis) < 6:
        raise ValueError(f"Expected >= 6 certified SqlAttributes in {path}, found {len(kpis)}")
    return tuple(kpis)


def _normalize_sql_value(val: Any) -> Any:
    """Convert Postgres driver types (Decimal, datetime, UUID) to canonical JSON-safe primitives."""
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, UUID):
        return str(val)
    return val


def _hash_rows(rows: list[dict[str, Any]]) -> str:
    normalized = [{k: _normalize_sql_value(v) for k, v in row.items()} for row in rows]
    canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _detect_unanswerable(question: str) -> tuple[bool, str]:
    q = question.strip()
    if not q:
        return True, "Question is empty."
    for pattern, reason in _UNANSWERABLE_PATTERNS:
        if pattern.search(q):
            return True, reason
    return False, ""


_REA_WORD_RE = re.compile(r"\brea\b", re.IGNORECASE)


def _route_question_to_kpi(question: str, kpis: Sequence[CertifiedKPI]) -> CertifiedKPI | None:
    q_low = question.lower()
    by_id = {k.kpi_id: k for k in kpis}

    if _REA_WORD_RE.search(q_low) or any(
        tok in q_low for tok in ("ledger", "tamper", "disburs", "hash", "event")
    ):
        return by_id.get("kpi_rea_ledger_disbursement_integrity")
    if any(tok in q_low for tok in ("quarantin", "mece", "incomplete", "outlier", "defect")):
        return by_id.get("kpi_quarantined_sovereign_audit")
    if any(
        tok in q_low for tok in ("corporate", "sector", "altman", "piotroski", "firm", "company")
    ):
        return by_id.get("kpi_corporate_sdg12_sector_benchmark")
    if any(
        tok in q_low
        for tok in ("ember", "unep", "carbon", "intensity", "gco2", "dmc", "cleanest grid")
    ):
        return by_id.get("kpi_ember_unep_carbon_intensity_leaders")
    if any(tok in q_low for tok in ("africa", "alpha", "underserved", "top 10", "top10")):
        return by_id.get("kpi_africa_underserved_green_alpha_top10")
    if any(
        tok in q_low
        for tok in ("quadrant", "global", "distribution", "sovereign", "summary", "how many")
    ):
        return by_id.get("kpi_global_quadrant_distribution")
    if any(tok in q_low for tok in ("sdg12", "sdg 12")):
        return by_id.get("kpi_corporate_sdg12_sector_benchmark")
    return None


def _run_coro_sync[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class AutoOntologyMCPClient:
    """Executes read-only certified ontology queries via MCP or PostgreSQL verigreen_ontology_ro."""

    def __init__(
        self,
        *,
        repo_root: Path,
        mcp_url: str | None = None,
        enable_mcp: bool | None = None,
        ontology_database_url: str | None = None,
        ontology_yaml: Path | None = None,
    ) -> None:
        self._root = repo_root.resolve()
        self._mcp_url = mcp_url or os.getenv("AUTO_ONTOLOGY_MCP_URL", DEFAULT_MCP_URL)
        if enable_mcp is None:
            env_flag = os.getenv("AUTO_ONTOLOGY_ENABLED", "false").strip().lower()
            self._enable_mcp = env_flag in {"1", "true", "yes"}
        else:
            self._enable_mcp = enable_mcp
        raw_pg_url = ontology_database_url or os.getenv("ONTOLOGY_DATABASE_URL", "")
        cleaned_pg_url = raw_pg_url.strip()
        self._ontology_db_url: str | None = (
            normalize_postgres_url(cleaned_pg_url) if cleaned_pg_url else None
        )
        self._ro_engine: Any | None = None
        self._ro_engine_lock = threading.Lock()
        self._yaml_path = (ontology_yaml or (self._root / DEFAULT_ONTOLOGY_YAML_REL)).resolve()
        self._kpis = load_ossie_ontology(str(self._yaml_path))

    def list_certified_kpis(self) -> list[dict[str, Any]]:
        """Return metadata for all 6 certified SqlAttribute KPIs."""
        return [
            {
                "kpi_id": k.kpi_id,
                "name": k.name,
                "term_id": k.term_id,
                "description": k.description,
                "tables": list(k.tables),
                "grain_note": k.grain_note,
                "sql": k.sql,
            }
            for k in self._kpis
        ]

    def check_readiness(self) -> dict[str, Any]:
        """Report readiness of compiled Ossie YAML and local/Postgres/MCP execution."""
        return {
            "ready": len(self._kpis) >= 6,
            "compiled_kpis": len(self._kpis),
            "database_role": "verigreen_ontology_ro",
            "postgres_ro_configured": self._ontology_db_url is not None,
            "mcp_enabled": self._enable_mcp,
            "mcp_url": self._mcp_url,
        }

    def check_answerable(self, question: str) -> dict[str, Any]:
        """Pre-flight safety, PII, grain, and KPI coverage check."""
        unanswerable, reason = _detect_unanswerable(question)
        if unanswerable:
            return {"answerable": False, "kpi_id": "", "reason": reason}
        matched = _route_question_to_kpi(question, self._kpis)
        if matched is None:
            return {
                "answerable": False,
                "kpi_id": "",
                "reason": "Question falls outside VeriGreen's 6 certified semantic KPIs.",
            }
        return {"answerable": True, "kpi_id": matched.kpi_id, "reason": "matched_certified_kpi"}

    async def _query_via_mcp_async(self, question: str) -> dict[str, Any] | None:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient(
            {
                "auto_ontology": {
                    "transport": "streamable_http",
                    "url": self._mcp_url,
                    "timeout": 10.0,
                }
            }
        )
        tools = await client.get_tools(server_name="auto_ontology")
        by_name = {t.name: t for t in tools}
        if "check_readiness" in by_name:
            readiness = await by_name["check_readiness"].ainvoke({})
            if isinstance(readiness, dict) and not readiness.get("ready", True):
                _LOG.warning("Auto Ontology MCP readiness reported False; falling back.")
                return None
        if "check_answerable" in by_name:
            cov = await by_name["check_answerable"].ainvoke({"question": question})
            if isinstance(cov, dict) and cov.get("answerable") is False:
                return {
                    "answerable": False,
                    "status": "UNANSWERABLE",
                    "answer_summary": str(cov.get("reason") or "Question outside semantic layer."),
                    "sql_query": "",
                    "rows": [],
                }
        if "ask_question" not in by_name:
            return None
        raw = await by_name["ask_question"].ainvoke({"question": question})
        if isinstance(raw, str):
            raw = json.loads(raw)
        if not isinstance(raw, dict):
            return None
        sql = assert_read_only_sql(str(raw.get("sql") or raw.get("sql_query") or ""))
        rows = list(raw.get("rows") or [])[:MAX_CERTIFIED_ROWS]
        return {
            "answerable": True,
            "status": "ANSWERED",
            "answer_summary": str(raw.get("answer") or raw.get("answer_summary") or "MCP answer"),
            "sql_query": sql,
            "rows": rows,
            "truncated": bool(raw.get("truncated", False)),
        }

    def _execute_postgres_ro_sql(
        self,
        safe_sql: str,
        params: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        assert self._ontology_db_url is not None
        with self._ro_engine_lock:
            if self._ro_engine is None:
                self._ro_engine = create_engine(self._ontology_db_url, pool_pre_ping=True)
            engine = self._ro_engine
        with engine.connect() as conn, conn.begin():
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text("SET LOCAL statement_timeout = '15000'"))
            res = conn.execute(text(safe_sql), params or {})
            return [
                {k: _normalize_sql_value(v) for k, v in dict(row).items()}
                for row in res.mappings().fetchmany(MAX_CERTIFIED_ROWS)
            ]

    def _execute_local_sql(
        self,
        sql: str,
        rea_events: Sequence[StoredREAEvent] | None = None,
        params: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        safe_sql = assert_read_only_sql(sql)
        if self._ontology_db_url is not None:
            try:
                return self._execute_postgres_ro_sql(safe_sql, params=params)
            except Exception as exc:
                _LOG.warning(f"PostgreSQL RO ontology query failed ({exc!r}); using SQLite mirror.")
        conn = build_inmemory_sqlite_mirror(self._root, rea_events=rea_events)
        try:
            cursor = conn.execute(safe_sql, params or {})
            return [dict(row) for row in cursor.fetchmany(MAX_CERTIFIED_ROWS)]
        finally:
            conn.close()

    def _unanswerable_response(self, question: str, reason: str) -> dict[str, Any]:
        empty_hash = _hash_rows([])
        return {
            "question": question,
            "answerable": False,
            "status": "UNANSWERABLE",
            "answer_summary": reason,
            "certified_kpi_id": "unanswerable",
            "sql_query": "",
            "result_sha256": empty_hash,
            "evidence_call_id": f"ontology:unanswerable:{empty_hash[:12]}",
            "row_count": 0,
            "truncated": False,
            "rows": [],
            "source_mode": "certified_sql_fallback",
        }

    def _run_local_certified_fallback(
        self,
        question: str,
        rea_events: Sequence[StoredREAEvent] | None = None,
    ) -> dict[str, Any]:
        pre = self.check_answerable(question)
        if not pre["answerable"]:
            return self._unanswerable_response(question, str(pre["reason"]))
        kpi_id = str(pre["kpi_id"])
        kpi = next(item for item in self._kpis if item.kpi_id == kpi_id)
        rows = self._execute_local_sql(kpi.sql, rea_events=rea_events)
        rhash = _hash_rows(rows)
        summary = self._summarize_kpi_rows(kpi.kpi_id, rows)
        return {
            "question": question,
            "answerable": True,
            "status": "ANSWERED",
            "answer_summary": summary,
            "certified_kpi_id": kpi.kpi_id,
            "sql_query": kpi.sql,
            "result_sha256": rhash,
            "evidence_call_id": f"ontology:{kpi.kpi_id}:{rhash[:12]}",
            "row_count": len(rows),
            "truncated": len(rows) >= kpi.max_rows,
            "rows": rows,
            "source_mode": "certified_sql_fallback",
        }

    def _format_mcp_response(self, question: str, mcp_res: dict[str, Any]) -> dict[str, Any]:
        if not bool(mcp_res.get("answerable", True)):
            return self._unanswerable_response(
                question, str(mcp_res.get("answer_summary") or "Question outside semantic layer.")
            )
        rows = list(mcp_res.get("rows") or [])
        rhash = _hash_rows(rows)
        matched = _route_question_to_kpi(question, self._kpis)
        kpi_id = matched.kpi_id if matched is not None else "mcp_certified_dynamic"
        return {
            "question": question,
            "answerable": True,
            "status": "ANSWERED",
            "answer_summary": str(mcp_res["answer_summary"]),
            "certified_kpi_id": kpi_id,
            "sql_query": str(mcp_res["sql_query"]),
            "result_sha256": rhash,
            "evidence_call_id": f"ontology:{kpi_id}:{rhash[:12]}",
            "row_count": len(rows),
            "truncated": bool(mcp_res.get("truncated", False)),
            "rows": rows,
            "source_mode": "auto_ontology_mcp",
        }

    def ask_question(
        self,
        question: str,
        *,
        rea_events: Sequence[StoredREAEvent] | None = None,
    ) -> dict[str, Any]:
        """Run safety/grain check, try MCP first if enabled, else fall back to certified SQL."""
        blocked, reason = _detect_unanswerable(question)
        if blocked:
            return self._unanswerable_response(question, reason)

        if self._enable_mcp:
            try:
                mcp_res: dict[str, Any] | None = _run_coro_sync(self._query_via_mcp_async(question))
                if mcp_res is not None:
                    return self._format_mcp_response(question, mcp_res)
            except ValueError as exc:
                _LOG.warning(f"Blocked unsafe SQL emitted by MCP server: {exc}")
                return self._unanswerable_response(question, f"Blocked unsafe MCP SQL: {exc}")
            except Exception as exc:
                _LOG.warning(f"Auto Ontology MCP transport failed ({exc!r}); using fallback.")

        return self._run_local_certified_fallback(question, rea_events=rea_events)

    async def ask_question_async(
        self,
        question: str,
        *,
        rea_events: Sequence[StoredREAEvent] | None = None,
    ) -> dict[str, Any]:
        """Non-blocking async ontology execution for FastAPI SSE endpoints."""
        blocked, reason = _detect_unanswerable(question)
        if blocked:
            return self._unanswerable_response(question, reason)

        if self._enable_mcp:
            try:
                mcp_res = await self._query_via_mcp_async(question)
                if mcp_res is not None:
                    return self._format_mcp_response(question, mcp_res)
            except ValueError as exc:
                _LOG.warning(f"Blocked unsafe SQL emitted by MCP server: {exc}")
                return self._unanswerable_response(question, f"Blocked unsafe MCP SQL: {exc}")
            except Exception as exc:
                _LOG.warning(f"Auto Ontology MCP transport failed ({exc!r}); using fallback.")

        return await asyncio.to_thread(
            self._run_local_certified_fallback, question, rea_events=rea_events
        )

    def ask_country_baseline(
        self,
        iso3: str,
        industry_isic: str,
        *,
        rea_events: Sequence[StoredREAEvent] | None = None,
    ) -> dict[str, Any]:
        """Lookup verified sovereign context via certified SQL for LangGraph analyze_node."""
        target = iso3.strip().upper()[:3] or "NGA"
        sql = assert_read_only_sql(
            """
            SELECT iso3, country_name, axis1_financial_access_score,
                   axis2_resource_efficiency_score, quadrant_id, verigreen_quadrant,
                   findex_account_pct, ext_ember_gco2_per_kwh, ext_unep_dmc_per_gdp,
                   has_complete_dual_axis_evidence
            FROM country_latest_quadrant
            WHERE iso3 = :iso3
            LIMIT 1
            """
        )
        rows = self._execute_local_sql(sql, rea_events=rea_events, params={"iso3": target})
        rhash = _hash_rows(rows)
        row = rows[0] if rows else {}
        return {
            "country_iso3": target,
            "industry_isic": industry_isic,
            "verigreen_quadrant": row.get("verigreen_quadrant", "Unmapped"),
            "quadrant_id": row.get("quadrant_id", "unmapped"),
            "findex_account_pct": row.get("findex_account_pct"),
            "ext_ember_gco2_per_kwh": row.get("ext_ember_gco2_per_kwh"),
            "ext_unep_dmc_per_gdp": row.get("ext_unep_dmc_per_gdp"),
            "sql_query": sql,
            "result_sha256": rhash,
            "evidence_call_id": f"ontology:country_{target}:{rhash[:12]}",
            "source_mode": "certified_sql_fallback",
        }

    @staticmethod
    def _summarize_kpi_rows(kpi_id: str, rows: list[dict[str, Any]]) -> str:
        if kpi_id == "kpi_africa_underserved_green_alpha_top10":
            top_names = ", ".join(str(r.get("country_name")) for r in rows[:3]) or "None"
            return (
                f"Identified {len(rows)} top verified Underserved Green Alpha African sovereigns "
                f"(top 3: {top_names})."
            )
        if kpi_id == "kpi_global_quadrant_distribution":
            total = sum(int(r.get("sovereign_count") or 0) for r in rows)
            return f"Certified Gold panel covers {total} verified sovereigns across {len(rows)} quadrants."
        if kpi_id == "kpi_quarantined_sovereign_audit":
            total = sum(int(r.get("sovereign_count") or 0) for r in rows)
            return f"MECE quarantine isolated {total} incomplete/outlier sovereign records prior to sizing."
        if kpi_id == "kpi_corporate_sdg12_sector_benchmark":
            top_sec = rows[0]["sector"] if rows else "N/A"
            return f"Corporate SDG 12 benchmark covers {len(rows)} sectors (top green efficiency: {top_sec})."
        if kpi_id == "kpi_rea_ledger_disbursement_integrity":
            total = sum(int(r.get("event_count") or 0) for r in rows)
            return f"REA ledger holds {total} hash-chained events across {len(rows)} event types."
        if kpi_id == "kpi_ember_unep_carbon_intensity_leaders":
            cleanest = rows[0]["country_name"] if rows else "N/A"
            return f"Ember + UNEP clean-grid leaderboard returned {len(rows)} African sovereigns (lowest carbon intensity: {cleanest})."
        return f"Executed certified KPI {kpi_id} returning {len(rows)} rows."
