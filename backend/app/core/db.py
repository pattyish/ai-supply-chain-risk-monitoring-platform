"""SQLAlchemy async engine/session setup. SQLite for local dev; the schema is
plain enough (no SQLite-only types) that swapping `database_url` to a Postgres
DSN is the only change needed to move to Postgres later.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models import (
    Base,  # noqa: F401 - importing app.models registers every table on Base.metadata
)

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=False, future=True)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    """Context-manager form for use in background tasks (outside FastAPI DI)."""
    async with async_session_factory() as session:
        yield session
