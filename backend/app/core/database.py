"""Async database engine and session management for Twiggy Genie.

Uses SQLAlchemy 2.x async with asyncpg against Neon PostgreSQL.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings


def create_engine(db_url: str | None = None):
    """Create the async SQLAlchemy engine.

    ``db_url`` is optional so callers (e.g. tests) can inject a different URL.
    """
    url = db_url or settings.database_url
    return create_async_engine(
        url,
        echo=settings.app_debug,
        pool_pre_ping=True,
        pool_recycle=300,
    )


def create_session_factory(engine):
    """Create an async session factory bound to ``engine``."""
    return async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


_engine = create_engine(settings.database_url) if settings.database_url else None
_session_factory = create_session_factory(_engine) if _engine is not None else None


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a transaction-scoped async session.

    Rolls back on any exception so HTTP errors never leak partial writes.
    """
    if _session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured")
    async with _session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def dispose_engine() -> None:
    """Dispose of the engine (useful on application shutdown)."""
    if _engine is not None:
        await _engine.dispose()


__all__ = [
    "create_engine",
    "create_session_factory",
    "get_db",
    "dispose_engine",
    "_engine",
    "_session_factory",
]
