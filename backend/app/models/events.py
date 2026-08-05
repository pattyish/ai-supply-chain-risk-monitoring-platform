"""SQLAlchemy model mirroring `app.core.event_schema.RiskEvent` - the single
table every pillar writes into and every reader (API, frontend, agent
retrieval, case manager) reads from.

`matched_entity_table`/`matched_entity_id`/`match_status` are populated by
`app/core/entity_resolution.py` after persistence: they record which real
supply-chain record (if any) this event's `(entity_type, entity_id)` string
was resolved to, per the doc's §11 "attempt to match, flag uncertain matches"
requirement.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RiskEventORM(Base):
    __tablename__ = "risk_events"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_pillar: Mapped[str] = mapped_column(String(32), index=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(128), index=True)
    entity_name: Mapped[str] = mapped_column(String(256))
    severity: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(256))
    description: Mapped[str] = mapped_column(String)
    confidence: Mapped[float] = mapped_column(Float)
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    matched_entity_table: Mapped[str | None] = mapped_column(String(32), nullable=True)
    matched_entity_id: Mapped[int | None] = mapped_column(nullable=True)
    match_status: Mapped[str] = mapped_column(String(24), default="unmatched", index=True)
