"""Certified semantic query MCP adapter & read-only SQL execution layer."""

from __future__ import annotations

from verigreen_ai.mcp.ontology_client import (
    AutoOntologyMCPClient,
    CertifiedKPI,
    assert_read_only_sql,
    load_ossie_ontology,
)

__all__ = [
    "AutoOntologyMCPClient",
    "CertifiedKPI",
    "assert_read_only_sql",
    "load_ossie_ontology",
]
