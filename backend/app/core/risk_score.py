"""Unified risk score computation, shared by the /metrics endpoint and the
agent's `get_risk_score` tool so both report the exact same number.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.event_schema import SEVERITY_WEIGHT
from app.models.events import RiskEventORM

LOOKBACK_HOURS = 72


async def compute_risk_metrics(session: AsyncSession) -> dict:
    cutoff = datetime.now(UTC) - timedelta(hours=LOOKBACK_HOURS)
    stmt = select(RiskEventORM).where(RiskEventORM.created_at >= cutoff)
    result = await session.execute(stmt)
    rows = list(result.scalars().all())

    # Facilities monitored is a standing count, not windowed - a facility with
    # no recent alerts is still being watched.
    facility_stmt = select(RiskEventORM.entity_id).where(RiskEventORM.entity_type == "facility").distinct()
    facility_result = await session.execute(facility_stmt)
    facilities_monitored = len(facility_result.scalars().all())

    severity_counts = {"info": 0, "warning": 0, "critical": 0}
    pillar_counts: dict[str, int] = {}
    entities_at_risk: set[str] = set()
    shipments_at_risk: set[str] = set()
    weighted_sum = 0.0

    for row in rows:
        severity_counts[row.severity] = severity_counts.get(row.severity, 0) + 1
        pillar_counts[row.source_pillar] = pillar_counts.get(row.source_pillar, 0) + 1
        weighted_sum += SEVERITY_WEIGHT.get(row.severity, 1) * row.confidence
        if row.severity in ("warning", "critical"):
            entities_at_risk.add(f"{row.entity_type}:{row.entity_id}")
            if row.entity_type in ("shipment", "lane", "sku"):
                shipments_at_risk.add(f"{row.entity_type}:{row.entity_id}")

    # Normalize into a 0-100 unified risk score: weighted severity volume,
    # saturating so a handful of criticals doesn't blow past 100.
    max_reasonable = 40.0
    risk_score = min(100.0, round((weighted_sum / max_reasonable) * 100, 1)) if rows else 0.0

    return {
        "risk_score": risk_score,
        "active_alerts": severity_counts["warning"] + severity_counts["critical"],
        "critical_alerts": severity_counts["critical"],
        "facilities_monitored": facilities_monitored,
        "shipments_at_risk": len(shipments_at_risk),
        "severity_counts": severity_counts,
        "events_by_pillar": pillar_counts,
        "entities_at_risk": len(entities_at_risk),
        "lookback_hours": LOOKBACK_HOURS,
        "total_events": len(rows),
    }
