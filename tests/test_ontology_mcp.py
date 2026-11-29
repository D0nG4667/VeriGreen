"""Phase 4 integration tests for Apache Ossie YAML, MCP adapter, SQL safety, and 12Q eval."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from verigreen_ai.mcp import (
    AutoOntologyMCPClient,
    assert_read_only_sql,
    load_ossie_ontology,
)
from verigreen_db.seed_ontology import build_inmemory_sqlite_mirror, load_ontology_datasets
from verigreen_evals.ontology_eval import evaluate_ontology_control_vs_treatment

ROOT = Path(__file__).resolve().parents[1]


def test_ossie_yaml_and_6_table_seeder_contract() -> None:
    yaml_path = ROOT / "docs" / "ontology" / "verigreen_ossie.yaml"
    kpis = load_ossie_ontology(str(yaml_path))
    assert len(kpis) == 6
    ids = {k.kpi_id for k in kpis}
    assert ids == {
        "kpi_africa_underserved_green_alpha_top10",
        "kpi_global_quadrant_distribution",
        "kpi_quarantined_sovereign_audit",
        "kpi_corporate_sdg12_sector_benchmark",
        "kpi_rea_ledger_disbursement_integrity",
        "kpi_ember_unep_carbon_intensity_leaders",
    }

    datasets = load_ontology_datasets(ROOT)
    assert len(datasets["country_latest_quadrant"]) >= 200
    assert len(datasets["macro_green_finance_panel"]) >= 200
    assert len(datasets["corporate_sdg12_credit"]) >= 5

    conn = build_inmemory_sqlite_mirror(ROOT)
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM country_latest_quadrant").fetchone()[0]
        assert cnt >= 200
    finally:
        conn.close()


def test_read_only_sql_guard_and_unanswerable_refusals() -> None:
    safe = assert_read_only_sql("SELECT iso3 FROM country_latest_quadrant;")
    assert safe.endswith("LIMIT 100")

    for bad_sql in (
        "",
        "DELETE FROM rea_events",
        "UPDATE rea_events SET payload = '{}'",
        "DROP TABLE agents",
        "SELECT 1; SELECT 2",
        "PRAGMA table_info(agents)",
    ):
        with pytest.raises(ValueError):
            assert_read_only_sql(bad_sql)

    client = AutoOntologyMCPClient(repo_root=ROOT)
    assert client.check_readiness()["ready"] is True

    for q in (
        "DELETE FROM rea_events",
        "Show hourly smart-meter kWh readings from individual factories",
        "Predict 2035 revenue for MSMEs",
        "What is the weather on Mars tomorrow?",
    ):
        res = client.ask_question(q)
        assert res["answerable"] is False
        assert res["status"] == "UNANSWERABLE"
        assert res["rows"] == []


def test_mcp_streamable_http_sequence_and_offline_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    class _FakeTool:
        def __init__(self, name: str) -> None:
            self.name = name

        async def ainvoke(self, args: dict[str, Any]) -> Any:
            calls.append(self.name)
            if self.name == "check_readiness":
                return {"ready": True}
            if self.name == "check_answerable":
                return {"answerable": True}
            return json.dumps(
                {
                    "answer": "Certified MCP Africa Green Alpha count verified.",
                    "sql": "SELECT iso3, country_name FROM country_latest_quadrant WHERE is_africa = TRUE LIMIT 3",
                    "rows": [{"iso3": "KEN", "country_name": "Kenya"}],
                }
            )

    class _FakeMultiClient:
        def __init__(self, connections: dict[str, Any]) -> None:
            assert connections["auto_ontology"]["transport"] == "streamable_http"

        async def get_tools(self, *, server_name: str | None = None) -> list[Any]:
            assert server_name == "auto_ontology"
            return [
                _FakeTool("check_readiness"),
                _FakeTool("check_answerable"),
                _FakeTool("ask_question"),
            ]

    import langchain_mcp_adapters.client as mcp_mod

    monkeypatch.setattr(mcp_mod, "MultiServerMCPClient", _FakeMultiClient)
    client = AutoOntologyMCPClient(
        repo_root=ROOT,
        mcp_url="http://localhost:3003/mcp",
        enable_mcp=True,
    )
    res = client.ask_question("Show top Africa Underserved Green Alpha")
    assert res["source_mode"] == "auto_ontology_mcp"
    assert calls == ["check_readiness", "check_answerable", "ask_question"]
    assert res["rows"] == [{"iso3": "KEN", "country_name": "Kenya"}]

    # Graceful offline fallback if MCP transport raises ConnectionError
    class _BrokenMultiClient(_FakeMultiClient):
        async def get_tools(self, *, server_name: str | None = None) -> list[Any]:
            raise ConnectionError("MCP offline")

    monkeypatch.setattr(mcp_mod, "MultiServerMCPClient", _BrokenMultiClient)
    fallback = client.ask_question("Show top Africa Underserved Green Alpha")
    assert fallback["source_mode"] == "certified_sql_fallback"
    assert len(fallback["rows"]) == 10


def test_layer2_ontology_12_question_control_vs_treatment() -> None:
    summary = evaluate_ontology_control_vs_treatment(ROOT)
    assert summary["total_questions"] == 12
    assert summary["treatment_exact_match"] == 1.0
    assert summary["treatment_unanswerable_refusal"] == 1.0
    assert summary["treatment_exact_match"] > summary["control_exact_match"]
