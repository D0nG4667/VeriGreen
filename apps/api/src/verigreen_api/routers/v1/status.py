"""Runtime operational telemetry route exposing live storage, ML, and ontology modes."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from verigreen_api.dependencies import AppContainer, get_container
from verigreen_api.schemas import RuntimeStatusResponse

router = APIRouter(prefix="/status", tags=["status"])


@router.get("", response_model=RuntimeStatusResponse)
def get_runtime_status(
    container: Annotated[AppContainer, Depends(get_container)],
) -> RuntimeStatusResponse:
    """Report live API operational modes so the web UI can display honest online state."""
    processed_dir = container.repo_root / "data" / "processed"
    has_models = (processed_dir / "inclusion_model.joblib").is_file() and (
        processed_dir / "efficiency_model.joblib"
    ).is_file()
    ml_mode: Literal["joblib_live", "country_prior_fallback"] = (
        "joblib_live" if has_models else "country_prior_fallback"
    )
    storage_mode: Literal["postgres", "in_memory"] = (
        "postgres" if container.settings.use_postgres else "in_memory"
    )
    if container.settings.auto_ontology_enabled:
        ontology_mode: Literal["auto_ontology_mcp", "postgres_ro", "sqlite_mirror"] = (
            "auto_ontology_mcp"
        )
    elif (container.settings.ontology_database_url or "").strip():
        ontology_mode = "postgres_ro"
    else:
        ontology_mode = "sqlite_mirror"

    snapshot = container.simulator_service.get_quadrants_snapshot()
    verified_count = int(snapshot.get("headline_kpis", {}).get("verified_sovereigns_count") or 0)
    try:
        rea_count = len(container.repo.list_events())
    except Exception:
        rea_count = 0

    return RuntimeStatusResponse(
        version=container.settings.app_version,
        storage_mode=storage_mode,
        ml_mode=ml_mode,
        ontology_mode=ontology_mode,
        rea_event_count=rea_count,
        verified_sovereigns_count=verified_count,
    )
