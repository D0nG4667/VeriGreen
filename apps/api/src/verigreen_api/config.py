"""Pydantic BaseSettings configuration for VeriGreen API."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Twelve-factor runtime configuration for FastAPI edge."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "VeriGreen API"
    app_version: str = "0.1.0"
    database_url: str = (
        "postgresql+psycopg://verigreen_app:verigreen_dev_pw@localhost:5432/verigreen"
    )
    use_postgres: bool = False
    ontology_database_url: str | None = None
    auto_ontology_enabled: bool = False
    auto_ontology_mcp_url: str = "http://auto-ontology-mcp:3003/mcp"
    repo_root: str | None = None
    investigator_model: str = "google_genai:gemini-2.5-flash"
    skeptic_model: str = "anthropic:claude-sonnet-4-5"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]


def get_settings() -> Settings:
    """Return runtime settings instance."""
    return Settings()
