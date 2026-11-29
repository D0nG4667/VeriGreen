"""Cross-model LLM routing factory isolating Investigator and Skeptic blind spots."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

DEFAULT_INVESTIGATOR_MODEL = "google_genai:gemini-2.5-flash"
DEFAULT_SKEPTIC_MODEL = "anthropic:claude-sonnet-4-5"

PROVIDER_ENV_KEYS: dict[str, str] = {
    "google_genai": "GOOGLE_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
}


def assert_distinct_models(investigator_model: str, skeptic_model: str) -> None:
    """Enforce cross-model isolation so Investigator and Skeptic never share blind spots."""
    inv = investigator_model.strip()
    sk = skeptic_model.strip()
    if not inv or not sk:
        raise ValueError("INVESTIGATOR_MODEL and SKEPTIC_MODEL must be non-empty.")
    if inv == sk:
        raise ValueError(
            f"INVESTIGATOR_MODEL and SKEPTIC_MODEL must differ for blind-spot isolation (got {inv})."
        )


@dataclass(frozen=True)
class ModelRoutingConfig:
    """Environment-driven cross-model configuration."""

    investigator_model: str
    skeptic_model: str

    @classmethod
    def from_env(cls) -> ModelRoutingConfig:
        """Load investigator and skeptic model IDs from env vars and enforce separation."""
        inv = os.getenv("INVESTIGATOR_MODEL", DEFAULT_INVESTIGATOR_MODEL)
        sk = os.getenv("SKEPTIC_MODEL", DEFAULT_SKEPTIC_MODEL)
        assert_distinct_models(inv, sk)
        return cls(investigator_model=inv, skeptic_model=sk)


def has_provider_credentials(model_id: str) -> bool:
    """Return True if the provider API key for model_id is set in the environment."""
    provider = model_id.split(":", 1)[0].strip().lower()
    env_var = PROVIDER_ENV_KEYS.get(provider)
    if env_var is None:
        return False
    return bool(os.getenv(env_var, "").strip())


def try_init_chat_model(model_id: str, *, temperature: float = 0.0) -> Any | None:
    """Initialize a LangChain chat model only when provider credentials are present."""
    if not has_provider_credentials(model_id):
        return None
    from langchain.chat_models import init_chat_model

    return init_chat_model(model_id, temperature=temperature)
