"""VeriGreen framework-agnostic agentic, prompt, LLM routing, and off-context ML core."""

from __future__ import annotations

from verigreen_ai.llm import ModelRoutingConfig, assert_distinct_models
from verigreen_ai.ml import ApplicantMLFeatures, score_applicant_off_context
from verigreen_ai.prompts import PromptSpec, load_prompt
from verigreen_ai.workflows import UnderwritingRunner, build_underwriting_graph

__all__ = [
    "ApplicantMLFeatures",
    "ModelRoutingConfig",
    "PromptSpec",
    "UnderwritingRunner",
    "assert_distinct_models",
    "build_underwriting_graph",
    "load_prompt",
    "score_applicant_off_context",
]
