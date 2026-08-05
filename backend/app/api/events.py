"""GET endpoints over the single unified `risk_events` table."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.core.event_schema import EntityType, RiskEvent, Severity, SourcePillar
from app.models.events import RiskEventORM

router = APIRouter(prefix="/events", tags=["events"], dependencies=[Depends(require_token)])


@router.get("", response_model=list[RiskEvent])
async def list_events(
    source_pillar: SourcePillar | None = None,
    entity_type: EntityType | None = None,
    severity: Severity | None = None,
    entity_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
) -> list[RiskEvent]:
    stmt = select(RiskEventORM).order_by(RiskEventORM.created_at.desc()).limit(limit)
    if source_pillar:
        stmt = stmt.where(RiskEventORM.source_pillar == source_pillar)
    if entity_type:
        stmt = stmt.where(RiskEventORM.entity_type == entity_type)
    if severity:
        stmt = stmt.where(RiskEventORM.severity == severity)
    if entity_id:
        stmt = stmt.where(RiskEventORM.entity_id == entity_id)

    result = await session.execute(stmt)
    return [RiskEvent.model_validate(row, from_attributes=True) for row in result.scalars().all()]


@router.get("/{event_id}", response_model=RiskEvent)
async def get_event(event_id: str, session: AsyncSession = Depends(get_session)) -> RiskEvent:
    row = await session.get(RiskEventORM, event_id)
    if row is None:
        raise HTTPException(status_code=404, detail="event not found")
    return RiskEvent.model_validate(row, from_attributes=True)
