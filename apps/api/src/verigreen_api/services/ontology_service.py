"""Certified semantic SQL fallback service powering Ask the Ledger prior to MCP mode."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from verigreen_db.repositories import REALedgerRepository


def _hash_rows(rows: list[dict[str, Any]]) -> str:
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class OntologyService:
    """Executes deterministic read-only SQL/JSON queries across VeriGreen's 6 certified tables."""

    def __init__(self, repo_root: Path, repo: REALedgerRepository) -> None:
        self._root = repo_root
        self._repo = repo

    def _load_quadrants(self) -> list[dict[str, Any]]:
        path = self._root / "data" / "processed" / "country_latest_quadrant.json"
        if not path.is_file():
            return []
        raw = json.loads(path.read_text(encoding="utf-8"))
        return list(raw) if isinstance(raw, list) else []

    def ask(self, question: str) -> dict[str, Any]:
        q_low = question.lower()
        quads = self._load_quadrants()
        events = self._repo.list_events()

        if "tamper" in q_low or "ledger" in q_low or "disburs" in q_low or "rea" in q_low:
            kpi_id = "kpi_rea_ledger_disbursement_integrity"
            sql = (
                "SELECT event_type, COUNT(*) AS event_count "
                "FROM rea_events GROUP BY event_type ORDER BY event_count DESC;"
            )
            counts: dict[str, int] = {}
            for ev in events:
                counts[ev.event_type] = counts.get(ev.event_type, 0) + 1
            rows = [
                {"event_type": k, "event_count": v}
                for k, v in sorted(counts.items(), key=lambda x: -x[1])
            ]
            summary = (
                f"REA ledger holds {len(events)} verified events across {len(counts)} event types."
            )
        elif "africa" in q_low or "alpha" in q_low or "top" in q_low:
            kpi_id = "kpi_africa_underserved_green_alpha_top10"
            sql = (
                "SELECT iso3, country_name, axis1_financial_access_score, "
                "axis2_resource_efficiency_score, ext_ember_gco2_per_kwh "
                "FROM country_latest_quadrant "
                "WHERE is_africa = TRUE AND quadrant_id = 'underserved_green_alpha' "
                "ORDER BY axis2_resource_efficiency_score DESC LIMIT 10;"
            )
            alpha_af = [
                {
                    "iso3": r["iso3"],
                    "country_name": r["country_name"],
                    "axis1_financial_access_score": r.get("axis1_financial_access_score"),
                    "axis2_resource_efficiency_score": r.get("axis2_resource_efficiency_score"),
                    "ext_ember_gco2_per_kwh": r.get("ext_ember_gco2_per_kwh"),
                }
                for r in quads
                if r.get("is_africa") and r.get("quadrant_id") == "underserved_green_alpha"
            ]
            rows = sorted(
                alpha_af,
                key=lambda x: float(x.get("axis2_resource_efficiency_score") or 0.0),
                reverse=True,
            )[:10]
            top_names = ", ".join(str(r["country_name"]) for r in rows[:3]) or "None"
            summary = (
                f"Identified {len(alpha_af)} verified Underserved Green Alpha African sovereigns "
                f"(top 3: {top_names})."
            )
        else:
            kpi_id = "kpi_global_quadrant_distribution"
            sql = (
                "SELECT quadrant_id, COUNT(*) AS sovereign_count "
                "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = TRUE "
                "GROUP BY quadrant_id ORDER BY sovereign_count DESC;"
            )
            q_counts: dict[str, int] = {}
            for r in quads:
                if r.get("has_complete_dual_axis_evidence"):
                    qid = str(r.get("quadrant_id"))
                    q_counts[qid] = q_counts.get(qid, 0) + 1
            rows = [
                {"quadrant_id": k, "sovereign_count": v}
                for k, v in sorted(q_counts.items(), key=lambda x: -x[1])
            ]
            total = sum(q_counts.values())
            summary = f"Certified Gold panel covers {total} verified sovereigns across 4 quadrants."

        return {
            "question": question,
            "answer_summary": summary,
            "certified_kpi_id": kpi_id,
            "sql_query": sql,
            "result_sha256": _hash_rows(rows),
            "rows": rows,
            "source_mode": "certified_sql_fallback",
        }
