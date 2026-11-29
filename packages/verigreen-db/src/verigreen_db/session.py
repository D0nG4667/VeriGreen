"""SQLAlchemy 2.0 async engine, sessionmaker, and connectivity checks for VeriGreen DB."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool


def normalize_postgres_url(database_url: str, *, driver: str | None = "psycopg") -> str:
    """Normalize Neon/Postgres URLs to SQLAlchemy psycopg or libpq form preserving query params."""
    cleaned = database_url.strip()
    if not cleaned:
        raise ValueError("Database URL must not be empty.")
    parts = urlsplit(cleaned)
    scheme = parts.scheme.lower()
    if scheme in {"postgres", "postgresql"} or scheme.startswith(("postgres+", "postgresql+")):
        target_scheme = f"postgresql+{driver}" if driver else "postgresql"
        return urlunsplit((target_scheme, parts.netloc, parts.path, parts.query, parts.fragment))
    return cleaned


def create_async_engine_from_url(database_url: str, *, use_null_pool: bool = True) -> AsyncEngine:
    """Create a SQLAlchemy 2.0 async engine safe across sync/async bridges and Neon PgBouncer."""
    url = normalize_postgres_url(database_url)
    if use_null_pool:
        return create_async_engine(url, poolclass=NullPool)
    return create_async_engine(url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Return an async session factory bound to the supplied engine."""
    return async_sessionmaker(engine, expire_on_commit=False)


async def check_db_connectivity(database_url: str, timeout_s: float = 2.0) -> bool:
    """Return True if PostgreSQL responds to SELECT 1 within timeout_s, else False."""
    engine: AsyncEngine | None = None
    try:
        engine = create_async_engine(
            normalize_postgres_url(database_url),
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
