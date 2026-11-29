"""Dependency injection container wiring Settings, REA ledger, LangGraph runner, and services."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from verigreen_ai.llm.factory import assert_distinct_models
from verigreen_ai.workflows.underwriting_graph import UnderwritingRunner
from verigreen_api.config import Settings, get_settings
from verigreen_api.services import OntologyService, ReplayService, SimulatorService
from verigreen_db.repositories import (
    InMemoryREALedgerRepository,
    PostgresREALedgerRepository,
    REALedgerRepository,
)
from verigreen_db.session import create_async_engine_from_url


def _resolve_repo_root(explicit_root: Path | None, settings: Settings) -> Path:
    if explicit_root is not None:
        return explicit_root.resolve()
    env_root = settings.repo_root or os.getenv("VERIGREEN_ROOT")
    if env_root:
        return Path(env_root).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file() and (parent / "data").is_dir():
            return parent
    return Path.cwd().resolve()


class AppContainer:
    """Singleton application container for FastAPI route dependencies."""

    def __init__(
        self,
        repo_root: Path | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        assert_distinct_models(
            self.settings.investigator_model,
            self.settings.skeptic_model,
        )
        self.repo_root = _resolve_repo_root(repo_root, self.settings)
        if self.settings.use_postgres:
            engine = create_async_engine_from_url(self.settings.database_url)
            self.repo: REALedgerRepository = PostgresREALedgerRepository(engine)
        else:
            self.repo = InMemoryREALedgerRepository()
        self.runner = UnderwritingRunner(
            repo=self.repo,
            repo_root=self.repo_root,
            investigator_model=self.settings.investigator_model,
            skeptic_model=self.settings.skeptic_model,
        )
        self.replay_service = ReplayService()
        self.simulator_service = SimulatorService(self.repo_root)
        self.ontology_service = OntologyService(
            self.repo_root,
            self.repo,
            mcp_url=self.settings.auto_ontology_mcp_url,
            enable_mcp=self.settings.auto_ontology_enabled,
            ontology_database_url=self.settings.ontology_database_url,
        )


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    """Return cached AppContainer dependency."""
    return AppContainer()
