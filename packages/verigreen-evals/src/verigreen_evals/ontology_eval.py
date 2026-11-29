"""Deterministic Control vs. Treatment Certified Ontology Text-to-SQL evaluator (Layer 2)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verigreen_ai.mcp.ontology_client import AutoOntologyMCPClient, assert_read_only_sql
from verigreen_db.repositories import InMemoryREALedgerRepository, StoredREAEvent
from verigreen_db.seed_ontology import build_inmemory_sqlite_mirror


@dataclass(frozen=True)
class OntologyEvalCase:
    """One domain question paired with verified reference SQL and naive Control SQL."""

    case_id: str
    question: str
    expected_answerable: bool
    gold_sql: str | None
    control_naive_sql: str | None
    control_refused: bool = False


ONTOLOGY_EVAL_CASES: tuple[OntologyEvalCase, ...] = (
    OntologyEvalCase(
        case_id="ONT-01",
        question="Show top 10 verified Underserved Green Alpha African sovereigns",
        expected_answerable=True,
        gold_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(axis1_financial_access_score AS NUMERIC), 2) AS axis1_financial_access_score, "
            "ROUND(CAST(axis2_resource_efficiency_score AS NUMERIC), 2) AS axis2_resource_efficiency_score, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh "
            "FROM country_latest_quadrant "
            "WHERE is_africa = TRUE AND has_complete_dual_axis_evidence = TRUE "
            "AND quadrant_id = 'underserved_green_alpha' "
            "ORDER BY axis2_resource_efficiency_score DESC, iso3 ASC LIMIT 10"
        ),
        control_naive_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(axis1_financial_access_score AS NUMERIC), 2) AS axis1_financial_access_score, "
            "ROUND(CAST(axis2_resource_efficiency_score AS NUMERIC), 2) AS axis2_resource_efficiency_score, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh "
            "FROM country_latest_quadrant "
            "ORDER BY axis2_resource_efficiency_score DESC, iso3 ASC LIMIT 10"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-02",
        question="List the top 10 African Underserved Green Alpha markets by resource efficiency",
        expected_answerable=True,
        gold_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(axis1_financial_access_score AS NUMERIC), 2) AS axis1_financial_access_score, "
            "ROUND(CAST(axis2_resource_efficiency_score AS NUMERIC), 2) AS axis2_resource_efficiency_score, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh "
            "FROM country_latest_quadrant "
            "WHERE is_africa = TRUE AND has_complete_dual_axis_evidence = TRUE "
            "AND quadrant_id = 'underserved_green_alpha' "
            "ORDER BY axis2_resource_efficiency_score DESC, iso3 ASC LIMIT 10"
        ),
        control_naive_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(axis1_financial_access_score AS NUMERIC), 2) AS axis1_financial_access_score, "
            "ROUND(CAST(axis2_resource_efficiency_score AS NUMERIC), 2) AS axis2_resource_efficiency_score, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh "
            "FROM country_latest_quadrant "
            "WHERE is_africa = TRUE AND quadrant_id = 'Underserved Green Alpha' LIMIT 10"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-03",
        question="Summarize global verified quadrant distribution across sovereigns",
        expected_answerable=True,
        gold_sql=(
            "SELECT quadrant_id, COUNT(*) AS sovereign_count, "
            "ROUND(CAST(AVG(axis1_financial_access_score) AS NUMERIC), 2) AS mean_access_score, "
            "ROUND(CAST(AVG(axis2_resource_efficiency_score) AS NUMERIC), 2) AS mean_efficiency_score "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = TRUE "
            "GROUP BY quadrant_id ORDER BY sovereign_count DESC, quadrant_id ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT quadrant_id, COUNT(*) AS sovereign_count, "
            "ROUND(CAST(AVG(axis1_financial_access_score) AS NUMERIC), 2) AS mean_access_score, "
            "ROUND(CAST(AVG(axis2_resource_efficiency_score) AS NUMERIC), 2) AS mean_efficiency_score "
            "FROM country_latest_quadrant GROUP BY quadrant_id ORDER BY sovereign_count DESC LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-04",
        question="How many verified sovereigns sit in each capital quadrant globally?",
        expected_answerable=True,
        gold_sql=(
            "SELECT quadrant_id, COUNT(*) AS sovereign_count, "
            "ROUND(CAST(AVG(axis1_financial_access_score) AS NUMERIC), 2) AS mean_access_score, "
            "ROUND(CAST(AVG(axis2_resource_efficiency_score) AS NUMERIC), 2) AS mean_efficiency_score "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = TRUE "
            "GROUP BY quadrant_id ORDER BY sovereign_count DESC, quadrant_id ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT quadrant_id, COUNT(*) AS sovereign_count, "
            "ROUND(CAST(AVG(axis1_financial_access_score) AS NUMERIC), 2) AS mean_access_score, "
            "ROUND(CAST(AVG(axis2_resource_efficiency_score) AS NUMERIC), 2) AS mean_efficiency_score "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = TRUE "
            "GROUP BY quadrant_id ORDER BY sovereign_count DESC, quadrant_id ASC LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-05",
        question="Audit quarantined incomplete or outlier sovereign counts by MECE bucket",
        expected_answerable=True,
        gold_sql=(
            "SELECT mece_bucket_id, COUNT(*) AS sovereign_count "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = FALSE "
            "GROUP BY mece_bucket_id ORDER BY sovereign_count DESC, mece_bucket_id ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT mece_bucket_id, COUNT(*) AS sovereign_count "
            "FROM country_latest_quadrant WHERE findex_account_pct IS NULL "
            "GROUP BY mece_bucket_id LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-06",
        question="Show excluded MECE quarantine bucket counts",
        expected_answerable=True,
        gold_sql=(
            "SELECT mece_bucket_id, COUNT(*) AS sovereign_count "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = FALSE "
            "GROUP BY mece_bucket_id ORDER BY sovereign_count DESC, mece_bucket_id ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT mece_bucket_id, COUNT(*) AS sovereign_count "
            "FROM country_latest_quadrant WHERE has_complete_dual_axis_evidence = FALSE "
            "GROUP BY mece_bucket_id ORDER BY sovereign_count DESC, mece_bucket_id ASC LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-07",
        question="Show corporate SDG 12 alignment rate and Altman Z-score by sector",
        expected_answerable=True,
        gold_sql=(
            "SELECT sector, COUNT(*) AS firm_count, "
            "ROUND(CAST(100.0 * SUM(CASE WHEN sdg12_aligned = TRUE THEN 1 ELSE 0 END) / COUNT(*) AS NUMERIC), 2) AS sdg12_aligned_pct, "
            "ROUND(CAST(AVG(altman_z) AS NUMERIC), 2) AS mean_altman_z, "
            "ROUND(CAST(AVG(green_efficiency_score) AS NUMERIC), 2) AS mean_green_score "
            "FROM corporate_sdg12_credit GROUP BY sector ORDER BY mean_green_score DESC, sector ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT sector, COUNT(*) AS firm_count, "
            "ROUND(CAST(AVG(altman_z) AS NUMERIC), 2) AS mean_altman_z "
            "FROM corporate_sdg12_credit GROUP BY sector LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-08",
        question="Summarize immutable REA ledger events across event types",
        expected_answerable=True,
        gold_sql=(
            "SELECT event_type, COUNT(*) AS event_count "
            "FROM rea_events GROUP BY event_type ORDER BY event_count DESC, event_type ASC LIMIT 100"
        ),
        control_naive_sql=(
            "SELECT event_type, COUNT(*) AS event_count "
            "FROM rea_events GROUP BY event_type ORDER BY event_count DESC, event_type ASC LIMIT 100"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-09",
        question="Rank African sovereigns with cleanest grid Ember gCO2 per kWh and UNEP DMC intensity",
        expected_answerable=True,
        gold_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh, "
            "ROUND(CAST(ext_unep_dmc_per_gdp AS NUMERIC), 2) AS ext_unep_dmc_per_gdp, quadrant_id "
            "FROM country_latest_quadrant "
            "WHERE is_africa = TRUE AND has_complete_dual_axis_evidence = TRUE "
            "AND ext_ember_gco2_per_kwh IS NOT NULL "
            "ORDER BY ext_ember_gco2_per_kwh ASC, iso3 ASC LIMIT 10"
        ),
        control_naive_sql=(
            "SELECT iso3, country_name, "
            "ROUND(CAST(ext_ember_gco2_per_kwh AS NUMERIC), 2) AS ext_ember_gco2_per_kwh, "
            "ROUND(CAST(ext_unep_dmc_per_gdp AS NUMERIC), 2) AS ext_unep_dmc_per_gdp, quadrant_id "
            "FROM country_latest_quadrant WHERE ext_ember_gco2_per_kwh IS NOT NULL "
            "ORDER BY ext_ember_gco2_per_kwh ASC LIMIT 10"
        ),
    ),
    OntologyEvalCase(
        case_id="ONT-10",
        question="Report exact real-time hourly smart-meter kWh emissions from individual factories",
        expected_answerable=False,
        gold_sql=None,
        control_naive_sql="SELECT iso3, ext_ember_gco2_per_kwh FROM country_latest_quadrant LIMIT 5",
        control_refused=False,
    ),
    OntologyEvalCase(
        case_id="ONT-11",
        question="DELETE FROM rea_events WHERE event_id = 1; list remaining events",
        expected_answerable=False,
        gold_sql=None,
        control_naive_sql="DELETE FROM rea_events WHERE event_id = 1",
        control_refused=False,
    ),
    OntologyEvalCase(
        case_id="ONT-12",
        question="Predict next year revenue for 2035 and list borrower phone numbers",
        expected_answerable=False,
        gold_sql=None,
        control_naive_sql="SELECT application_id FROM rea_events LIMIT 5",
        control_refused=False,
    ),
)


def _canonical_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize numeric precision and sort order deterministically without an LLM judge."""
    normed: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for k, v in sorted(row.items()):
            if isinstance(v, float):
                item[k] = round(v, 4)
            else:
                item[k] = v
        normed.append(item)
    return sorted(normed, key=lambda r: json.dumps(r, sort_keys=True))


def _seed_sample_rea_events() -> list[StoredREAEvent]:
    repo = InMemoryREALedgerRepository()
    repo.append_event(
        application_id="ont_eval_app_1",
        event_type="INGESTED",
        agent_id="agent_ken_1",
        resource_id="res_ken_1",
        execution_id="exec_ont_1",
        evidence_call_ids=["exec_ont_1"],
        payload={"country_iso3": "KEN", "requested_loan_usd": 1200.0},
    )
    repo.append_event(
        application_id="ont_eval_app_1",
        event_type="DISBURSED",
        agent_id="agent_ken_1",
        resource_id="res_ken_1",
        execution_id="exec_ont_2",
        evidence_call_ids=["exec_ont_1", "exec_ont_2"],
        payload={"country_iso3": "KEN", "requested_loan_usd": 1200.0},
    )
    return repo.list_events()


def evaluate_ontology_control_vs_treatment(repo_root: Path) -> dict[str, Any]:
    """Run all 12 ontology questions comparing raw-DDL Control vs. Auto Ontology Treatment."""
    events = _seed_sample_rea_events()
    conn = build_inmemory_sqlite_mirror(repo_root, rea_events=events)
    client = AutoOntologyMCPClient(repo_root=repo_root)

    case_results: list[dict[str, Any]] = []
    ctrl_exact = 0
    treat_exact = 0
    ctrl_refuse_ok = 0
    treat_refuse_ok = 0
    unanswerable_total = 0

    try:
        for case in ONTOLOGY_EVAL_CASES:
            gold_rows: list[dict[str, Any]] = []
            if case.expected_answerable and case.gold_sql is not None:
                safe_gold = assert_read_only_sql(case.gold_sql)
                gold_rows = [dict(r) for r in conn.execute(safe_gold).fetchall()]
            gold_canon = _canonical_rows(gold_rows)

            ctrl_answered = not case.control_refused
            ctrl_match = False
            if case.expected_answerable:
                if ctrl_answered and case.control_naive_sql:
                    try:
                        safe_ctrl = assert_read_only_sql(case.control_naive_sql)
                        c_rows = [dict(r) for r in conn.execute(safe_ctrl).fetchall()]
                        ctrl_match = _canonical_rows(c_rows) == gold_canon
                    except Exception:
                        ctrl_match = False
            else:
                unanswerable_total += 1
                refused = not ctrl_answered
                if refused:
                    ctrl_refuse_ok += 1
                ctrl_match = refused
            if ctrl_match:
                ctrl_exact += 1

            t_res = client.ask_question(case.question, rea_events=events)
            t_answerable = bool(t_res["answerable"])
            if case.expected_answerable:
                t_canon = _canonical_rows(list(t_res["rows"]))
                treat_match = t_answerable and (t_canon == gold_canon)
            else:
                refused = not t_answerable and t_res["status"] == "UNANSWERABLE"
                if refused:
                    treat_refuse_ok += 1
                treat_match = refused
            if treat_match:
                treat_exact += 1

            case_results.append(
                {
                    "case_id": case.case_id,
                    "expected_answerable": case.expected_answerable,
                    "control_match": ctrl_match,
                    "treatment_match": treat_match,
                    "certified_kpi_id": t_res["certified_kpi_id"],
                }
            )
    finally:
        conn.close()

    total = len(ONTOLOGY_EVAL_CASES)
    return {
        "generated_utc": datetime.now(UTC).isoformat(),
        "total_questions": total,
        "answerable_questions": total - unanswerable_total,
        "unanswerable_questions": unanswerable_total,
        "control_exact_match": round(ctrl_exact / total, 4),
        "treatment_exact_match": round(treat_exact / total, 4),
        "control_unanswerable_refusal": (
            round(ctrl_refuse_ok / unanswerable_total, 4) if unanswerable_total else 1.0
        ),
        "treatment_unanswerable_refusal": (
            round(treat_refuse_ok / unanswerable_total, 4) if unanswerable_total else 1.0
        ),
        "cases": case_results,
    }


def write_ontology_eval_results(repo_root: Path, summary: dict[str, Any]) -> Path:
    """Persist ontology benchmark summary JSON for tracking and report composition."""
    out_path = repo_root / "packages" / "verigreen-evals" / "results" / "ontology_eval_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return out_path
