"""FastAPI dependency providers."""

from __future__ import annotations

from verigreen_api.dependencies.container import AppContainer, get_container

__all__ = ["AppContainer", "get_container"]
