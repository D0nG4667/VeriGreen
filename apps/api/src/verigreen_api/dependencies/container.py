"""Dependency injection container wiring REA ledger, LangGraph runner, and services."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from verigreen_ai.workflows.underwriting_graph import UnderwritingRunner
from verigreen_api.services import OntologyService, ReplayService, SimulatorService
from verigreen_db.repositories import InMemoryREALedgerRepository


class AppContainer:
    """Singleton application container for FastAPI route dependencies."""

    def __init__(self, repo_root: Path | None = None) -> None:
        self.repo_root = (repo_root or Path.cwd()).resolve()
        self.repo = InMemoryREALedgerRepository()
        self.runner = UnderwritingRunner(repo=self.repo, repo_root=self.repo_root)
        self.replay_service = ReplayService()
        self.simulator_service = SimulatorService(self.repo_root)
        self.ontology_service = OntologyService(self.repo_root, self.repo)


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    """Return cached AppContainer dependency."""
    return AppContainer()
