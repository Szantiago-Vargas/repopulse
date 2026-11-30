"""Async database engine, session, and declarative base."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def create_async_engine_from_url(url: str) -> AsyncEngine:
    """Create an async engine. `pool_pre_ping` avoids stale connections."""
    return create_async_engine(url, pool_pre_ping=True, future=True)


_engine: AsyncEngine | None = None
_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return a process-wide async engine (lazily created)."""
    global _engine  # noqa: PLW0603
    if _engine is None:
        _engine = create_async_engine_from_url(get_settings().database_url)
    return _engine


def get_session_maker() -> async_sessionmaker[AsyncSession]:
    """Return a session factory bound to the global engine."""
    global _session_maker  # noqa: PLW0603
    if _session_maker is None:
        _session_maker = async_sessionmaker(get_engine(), expire_on_commit=False, class_=AsyncSession)
    return _session_maker


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async session per request."""
    async with get_session_maker()() as session:
        yield session
