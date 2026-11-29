"""SQLAlchemy 2.0 async engine, sessionmaker, and connectivity checks for VeriGreen DB."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_async_engine_from_url(database_url: str) -> AsyncEngine:
    """Create a pooled SQLAlchemy 2.0 async engine for PostgreSQL + pgvector."""
    return create_async_engine(database_url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Return an async session factory bound to the supplied engine."""
    return async_sessionmaker(engine, expire_on_commit=False)


async def check_db_connectivity(database_url: str, timeout_s: float = 2.0) -> bool:
    """Return True if PostgreSQL responds to SELECT 1 within timeout_s, else False."""
    engine: AsyncEngine | None = None
    try:
        engine = create_async_engine(
            database_url,
            connect_args={"connect_timeout": max(1, int(timeout_s))},
        )
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
    finally:
        if engine is not None:
            await engine.dispose()
