"""Certified semantic SQL service delegating cleanly to AutoOntologyMCPClient."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from verigreen_ai.mcp.ontology_client import AutoOntologyMCPClient
from verigreen_db.repositories import REALedgerRepository


class OntologyService:
    """Executes deterministic read-only queries across VeriGreen's 6 certified tables."""

    def __init__(self, repo_root: Path, repo: REALedgerRepository) -> None:
        self._root = repo_root
        self._repo = repo
        self._client = AutoOntologyMCPClient(repo_root=repo_root)

    def list_kpis(self) -> list[dict[str, Any]]:
        """Return certified SqlAttribute KPI definitions from verigreen_ossie.yaml."""
        return self._client.list_certified_kpis()

    def ask(self, question: str) -> dict[str, Any]:
        """Execute check_readiness -> check_answerable -> ask_question with live REA events."""
        events = self._repo.list_events()
        return self._client.ask_question(question, rea_events=events)

    async def astream_ask(self, question: str) -> AsyncIterator[dict[str, Any]]:
        """Stream semantic readiness, answerability, executed SQL, and rows via SSE."""
        readiness = self._client.check_readiness()
        yield {"event": "readiness", "data": readiness}

        answerability = self._client.check_answerable(question)
        yield {"event": "answerability", "data": answerability}

        result = self.ask(question)
        yield {
            "event": "sql_executed",
            "data": {
                "certified_kpi_id": result["certified_kpi_id"],
                "sql_query": result["sql_query"],
                "result_sha256": result["result_sha256"],
                "evidence_call_id": result["evidence_call_id"],
            },
        }
        yield {"event": "result", "data": result}
