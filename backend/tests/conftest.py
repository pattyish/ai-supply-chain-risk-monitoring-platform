from __future__ import annotations

import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-real")

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import Base  # noqa: F401 - registers every table on Base.metadata
from app.models.events import RiskEventORM


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def make_event_row():
    import uuid
    from datetime import UTC, datetime

    def _make(**overrides) -> RiskEventORM:
        defaults = dict(
            id=str(uuid.uuid4()),
            source_pillar="nlp",
            entity_type="sku",
            entity_id="SKU-4471",
            entity_name="Industrial Sensor Module X1",
            severity="warning",
            title="Test event",
            description="Test description",
            confidence=0.8,
            raw_payload={},
            created_at=datetime.now(UTC),
        )
        defaults.update(overrides)
        return RiskEventORM(**defaults)

    return _make
