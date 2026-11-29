"""Versioned YAML prompt store loader for VeriGreen agentic nodes."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROMPTS_BASE_DIR = Path(__file__).resolve().parents[3] / "prompts"
PACKAGED_PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts_yaml"


def _resolve_prompt_path(version: str, name: str) -> Path:
    repo_candidate = PROMPTS_BASE_DIR / version / f"{name}.yaml"
    if repo_candidate.is_file():
        return repo_candidate
    return PACKAGED_PROMPTS_DIR / version / f"{name}.yaml"


@dataclass(frozen=True)
class PromptSpec:
    """Validated prompt specification loaded from YAML."""

    name: str
    version: str
    role: str
    model_env: str
    system: str
    required_fields: tuple[str, ...]


@lru_cache(maxsize=16)
def load_prompt(name: str, version: str = "v1_0") -> PromptSpec:
    """Load and validate a versioned YAML prompt specification."""
    prompt_path = _resolve_prompt_path(version, name)
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt template not found: {prompt_path}")

    raw: Any = yaml.safe_load(prompt_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid YAML prompt structure in {prompt_path}")

    system = str(raw.get("system", "")).strip()
    role = str(raw.get("role", "")).strip()
    model_env = str(raw.get("model_env", "")).strip()
    if not system or not role or not model_env:
        raise ValueError(f"Prompt {prompt_path} missing required keys (role, model_env, system)")

    fields_raw = raw.get("required_fields") or []
    required_fields = tuple(str(item) for item in fields_raw)
    return PromptSpec(
        name=name,
        version=str(raw.get("version", version)),
        role=role,
        model_env=model_env,
        system=system,
        required_fields=required_fields,
    )
