"""Certified semantic SQL service delegating cleanly to AutoOntologyMCPClient."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from verigreen_ai.mcp.ontology_client import AutoOntologyMCPClient
from verigreen_db.repositories import REALedgerRepository, StoredREAEvent


class OntologyService:
    """Executes deterministic read-only queries across VeriGreen's 6 certified tables."""

    def __init__(
        self,
        repo_root: Path,
        repo: REALedgerRepository,
        *,
        mcp_url: str | None = None,
        enable_mcp: bool | None = None,
        ontology_database_url: str | None = None,
    ) -> None:
        self._root = repo_root
        self._repo = repo
        self._client = AutoOntologyMCPClient(
            repo_root=repo_root,
            mcp_url=mcp_url,
            enable_mcp=enable_mcp,
            ontology_database_url=ontology_database_url,
        )

    def list_kpis(self) -> list[dict[str, Any]]:
        """Return certified SqlAttribute KPI definitions from verigreen_ossie.yaml."""
        return self._client.list_certified_kpis()

    def ask(self, question: str) -> dict[str, Any]:
        """Execute check_readiness -> check_answerable -> ask_question with live REA events."""
        events = self._repo.list_events()
        return self._client.ask_question(question, rea_events=events)

    async def _list_events_nonblocking(self) -> list[StoredREAEvent]:
        async_fn = getattr(self._repo, "list_events_async", None)
        if callable(async_fn):
            return list(await async_fn())
        return await asyncio.to_thread(self._repo.list_events)

    async def astream_ask(self, question: str) -> AsyncIterator[dict[str, Any]]:
        """Stream semantic readiness, answerability, executed SQL, and rows non-blockingly."""
        readiness = await asyncio.to_thread(self._client.check_readiness)
        yield {"event": "readiness", "data": readiness}

        answerability = await asyncio.to_thread(self._client.check_answerable, question)
        yield {"event": "answerability", "data": answerability}

        events = await self._list_events_nonblocking()
        result = await self._client.ask_question_async(question, rea_events=events)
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
