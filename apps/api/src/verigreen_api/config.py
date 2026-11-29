"""Pydantic BaseSettings configuration for VeriGreen API."""

from __future__ import annotations

import json
from typing import Annotated, Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_DEFAULT_CORS_ORIGINS: tuple[str, ...] = ("http://localhost:3000", "http://127.0.0.1:3000")


def _clean_origin(raw: str) -> str:
    return raw.strip().rstrip("/")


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
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(_DEFAULT_CORS_ORIGINS)
    )
    cors_origin_regex: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def decode_cors_origins(cls, value: Any) -> list[str]:
        """Accept both JSON arrays and comma-separated origin lists, trimming whitespace and trailing slashes."""
        if value is None:
            return list(_DEFAULT_CORS_ORIGINS)
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list of origin strings.")
                items = [str(entry) for entry in parsed]
            else:
                items = raw.split(",")
        elif isinstance(value, (list, tuple, set)):
            items = [str(entry) for entry in value]
        else:
            raise ValueError("CORS_ORIGINS must be a JSON array, comma-separated string, or list.")

        cleaned = [_clean_origin(item) for item in items if _clean_origin(item)]
        return list(dict.fromkeys(cleaned))

    @field_validator("cors_origin_regex", mode="before")
    @classmethod
    def normalize_cors_origin_regex(cls, value: Any) -> str | None:
        """Convert blank CORS_ORIGIN_REGEX strings into None."""
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None


def get_settings() -> Settings:
    """Return runtime settings instance."""
    return Settings()
