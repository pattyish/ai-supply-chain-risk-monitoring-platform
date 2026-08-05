"""Persisted forecast snapshots (doc §13). The forecasting pillar's
`SkuForecastModel` previously only returned an ephemeral dict from
`forecast_next()`; this table keeps the latest forecast per subject queryable
by the impact calculator, risk cases, and the Copilot - and keeps
`previous_value` so callers can show the forecast's trend, not just its
current value.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ForecastORM(Base):
    __tablename__ = "forecasts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subject_type: Mapped[str] = mapped_column(String(24), index=True)  # shipment|component|supplier
    subject_id: Mapped[str] = mapped_column(String(64), index=True)
    predicted_value: Mapped[float] = mapped_column(Float)
    predicted_range_low: Mapped[float] = mapped_column(Float)
    predicted_range_high: Mapped[float] = mapped_column(Float)
    probability: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    previous_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    contributing_factors: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    data_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    limitations: Mapped[str] = mapped_column(String(256), default="")
