"""Risk-case management: the workflow layer that ties events, business
impact, and recommendations together into one thing a user can own, track,
and act on (doc §15). A case aggregates one or more `RiskEvent`s and links to
whichever real supply-chain records they were matched to.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

CASE_STATUSES = (
    "new",
    "under_review",
    "action_required",
    "awaiting_approval",
    "monitoring",
    "resolved",
    "dismissed",
)

OPEN_CASE_STATUSES = tuple(s for s in CASE_STATUSES if s not in ("resolved", "dismissed"))

# Recorded once a case is closed (doc's "did the predicted risk actually
# materialize" feedback loop) - the ground truth a human has to supply, since
# there's no live carrier/ERP integration to observe it automatically.
CASE_OUTCOME_STATUSES = ("confirmed", "partially_materialized", "false_positive")

RECOMMENDATION_ACTION_TYPES = (
    "contact_supplier",
    "request_supplier_confirmation",
    "request_recovery_plan",
    "expedite_full_shipment",
    "expedite_partial_shipment",
    "reallocate_inventory",
    "review_alternate_supplier",
    "reschedule_production",
    "escalate_compliance",
    "continue_monitoring",
    "dismiss_low_relevance",
)


class RiskCase(Base):
    __tablename__ = "risk_cases"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    case_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(256))
    summary: Mapped[str] = mapped_column(String, default="")
    severity: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(24), default="new", index=True)
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    due_date: Mapped[date | None] = mapped_column(nullable=True)
    primary_event_id: Mapped[str | None] = mapped_column(ForeignKey("risk_events.id"), nullable=True)
    financial_exposure: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    outcome_notes: Mapped[str] = mapped_column(String, default="")
    outcome_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped[object | None] = relationship("User")
    affected_records: Mapped[list[RiskCaseAffectedRecord]] = relationship(cascade="all, delete-orphan")
    linked_events: Mapped[list[RiskCaseEvent]] = relationship(cascade="all, delete-orphan")
    timeline: Mapped[list[RiskCaseTimelineEntry]] = relationship(
        cascade="all, delete-orphan", order_by="RiskCaseTimelineEntry.created_at"
    )
    recommendations: Mapped[list[Recommendation]] = relationship(cascade="all, delete-orphan")


class RiskCaseAffectedRecord(Base):
    """Generic link from a case to any real record it affects - avoids a wide
    FK column per record type on `RiskCase` itself. `record_type` is one of
    'supplier'|'component'|'purchase_order'|'shipment'|'inventory_item'|'production_order'.
    """

    __tablename__ = "risk_case_affected_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("risk_cases.id"))
    record_type: Mapped[str] = mapped_column(String(32), index=True)
    record_id: Mapped[int] = mapped_column(Integer)


class RiskCaseEvent(Base):
    __tablename__ = "risk_case_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("risk_cases.id"))
    event_id: Mapped[str] = mapped_column(ForeignKey("risk_events.id"))


class RiskCaseTimelineEntry(Base):
    __tablename__ = "risk_case_timeline_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("risk_cases.id"))
    entry_type: Mapped[str] = mapped_column(String(48))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    previous_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    new_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    actor: Mapped[object | None] = relationship("User")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("risk_cases.id"))
    action_type: Mapped[str] = mapped_column(String(48), index=True)
    reason: Mapped[str] = mapped_column(String)
    estimated_cost: Mapped[str] = mapped_column(String(32), default="")
    estimated_benefit: Mapped[str] = mapped_column(String(256), default="")
    expected_delay_reduction_days: Mapped[float] = mapped_column(Float, default=0.0)
    operational_effect: Mapped[str] = mapped_column(String(256), default="")
    assumptions: Mapped[str] = mapped_column(String, default="")
    risks: Mapped[str] = mapped_column(String, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.6)
    required_approver_role: Mapped[str] = mapped_column(String(32), default="supply_chain_manager")
    status: Mapped[str] = mapped_column(String(16), default="proposed", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
