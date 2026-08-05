"""GET /metrics - the unified risk score + counts the dashboard's top metric
row and pillar status strip are driven from.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.core.event_bus import event_bus
from app.core.pillar_status import PillarStatus, pillar_status_tracker
from app.core.risk_score import compute_risk_metrics

router = APIRouter(prefix="/metrics", tags=["metrics"], dependencies=[Depends(require_token)])


@router.get("")
async def get_metrics(session: AsyncSession = Depends(get_session)) -> dict:
    metrics = await compute_risk_metrics(session)
    metrics["bus_last_heartbeat"] = event_bus.last_heartbeat
    return metrics


@router.get("/pillars", response_model=list[PillarStatus])
async def get_pillar_statuses() -> list[PillarStatus]:
    return pillar_status_tracker.all()
