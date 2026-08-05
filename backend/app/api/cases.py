"""Risk Case endpoints (doc §15, §26): list with the status/severity/owner
filters, and the big detail assembly the case-detail page needs in one call.
Also the only write surface in this pass - assign owner, change status, and
select/dismiss a recommendation - each logged to the case's audit timeline
with the real acting user (doc §25).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.core.event_schema import RiskEvent
from app.core.impact import compute_component_impact
from app.models.cases import (
    CASE_OUTCOME_STATUSES,
    CASE_STATUSES,
    OPEN_CASE_STATUSES,
    Recommendation,
    RiskCase,
    RiskCaseAffectedRecord,
    RiskCaseEvent,
    RiskCaseTimelineEntry,
)
from app.models.events import RiskEventORM
from app.models.supply_chain import (
    Component,
    Facility,
    ProductionOrder,
    PurchaseOrder,
    Shipment,
    Supplier,
)
from app.models.users import User
from app.schemas.cases import (
    CaseUpdateRequest,
    OutcomeSummary,
    RecommendationOut,
    RecommendationSelectRequest,
    RiskCaseDetail,
    RiskCaseSummary,
    TimelineEntryOut,
)
from app.schemas.supply_chain import (
    ComponentImpactOut,
    ComponentSummary,
    ProductionOrderSummary,
    PurchaseOrderSummary,
    ShipmentSummary,
    SupplierSummary,
)
from app.schemas.users import UserSummary

router = APIRouter(prefix="/cases", tags=["cases"], dependencies=[Depends(require_token)])


async def _owner_summary(session: AsyncSession, case: RiskCase) -> UserSummary | None:
    if case.owner_user_id is None:
        return None
    owner = await session.get(User, case.owner_user_id)
    return UserSummary.model_validate(owner) if owner else None


async def _to_summary(session: AsyncSession, case: RiskCase) -> RiskCaseSummary:
    return RiskCaseSummary(
        id=case.id, case_number=case.case_number, title=case.title, severity=case.severity,
        status=case.status, due_date=case.due_date, financial_exposure=case.financial_exposure,
        confidence=case.confidence, priority_score=case.priority_score,
        created_at=case.created_at, updated_at=case.updated_at,
        owner=await _owner_summary(session, case),
    )


@router.get("", response_model=list[RiskCaseSummary])
async def list_cases(
    status: str | None = None,
    severity: str | None = None,
    owner_user_id: int | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[RiskCaseSummary]:
    stmt = select(RiskCase).order_by(RiskCase.priority_score.desc())
    if status:
        stmt = stmt.where(RiskCase.status == status)
    if severity:
        stmt = stmt.where(RiskCase.severity == severity)
    if owner_user_id is not None:
        stmt = stmt.where(RiskCase.owner_user_id == owner_user_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [await _to_summary(session, row) for row in rows]


@router.get("/outcomes/summary", response_model=OutcomeSummary)
async def get_outcomes_summary(session: AsyncSession = Depends(get_session)) -> OutcomeSummary:
    """Coverage + accuracy of the outcome feedback loop: of the cases that
    have actually been closed, how many have a recorded ground-truth outcome,
    and of those, how often the predicted risk was right. Both counts stay
    small until a pilot has real closed-case history - that's expected, not
    a bug; the mechanism existing is the prerequisite for it to grow."""
    closed = (
        await session.execute(select(RiskCase).where(RiskCase.status.in_(("resolved", "dismissed"))))
    ).scalars().all()
    with_outcome = [c for c in closed if c.outcome_status is not None]
    confirmed = sum(1 for c in with_outcome if c.outcome_status == "confirmed")
    partial = sum(1 for c in with_outcome if c.outcome_status == "partially_materialized")
    false_positive = sum(1 for c in with_outcome if c.outcome_status == "false_positive")
    accuracy_rate = (confirmed + partial) / len(with_outcome) if with_outcome else None
    return OutcomeSummary(
        closed_cases=len(closed),
        outcomes_recorded=len(with_outcome),
        confirmed=confirmed,
        partially_materialized=partial,
        false_positive=false_positive,
        accuracy_rate=round(accuracy_rate, 3) if accuracy_rate is not None else None,
    )


async def _record_lookup(session: AsyncSession, model: Any, ids: list[int]) -> list[Any]:
    if not ids:
        return []
    return list((await session.execute(select(model).where(model.id.in_(ids)))).scalars().all())


async def _simulate_impact(
    session: AsyncSession, component_ids: list[int], delay_reduction_days: float
) -> tuple[int, float]:
    """Total shortage quantity and financial exposure across the case's
    components if a recommendation with this delay reduction were adopted -
    the what-if lever behind each recommendation's "simulated" figures."""
    total_shortage = 0
    total_exposure = 0.0
    for component_id in component_ids:
        impact = await compute_component_impact(session, component_id, delay_reduction_days=delay_reduction_days)
        if impact:
            total_shortage += impact.shortage_quantity
            total_exposure += impact.financial_exposure
    return total_shortage, round(total_exposure, 2)


@router.get("/{case_id}", response_model=RiskCaseDetail)
async def get_case(case_id: int, session: AsyncSession = Depends(get_session)) -> RiskCaseDetail:
    case = await session.get(RiskCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")

    affected = (
        await session.execute(select(RiskCaseAffectedRecord).where(RiskCaseAffectedRecord.case_id == case_id))
    ).scalars().all()
    by_type: dict[str, list[int]] = {}
    for rec in affected:
        by_type.setdefault(rec.record_type, []).append(rec.record_id)

    suppliers = await _record_lookup(session, Supplier, by_type.get("supplier", []))
    components = await _record_lookup(session, Component, by_type.get("component", []))
    purchase_orders = await _record_lookup(session, PurchaseOrder, by_type.get("purchase_order", []))
    shipments = await _record_lookup(session, Shipment, by_type.get("shipment", []))
    production_orders = await _record_lookup(session, ProductionOrder, by_type.get("production_order", []))

    supplier_names = {s.id: s.name for s in suppliers}
    facility_ids = {po.facility_id for po in production_orders}
    facilities = await _record_lookup(session, Facility, list(facility_ids))
    facility_names = {f.id: f.name for f in facilities}

    impacts = []
    at_risk_production_order_ids: set[int] = set()
    for component_id in by_type.get("component", []):
        impact = await compute_component_impact(session, component_id)
        if impact:
            at_risk_production_order_ids.update(o.production_order_id for o in impact.affected_production_orders)
            impacts.append(
                ComponentImpactOut(
                    quantity_on_hand=impact.quantity_on_hand,
                    quantity_allocated=impact.quantity_allocated,
                    quantity_available=impact.quantity_available,
                    safety_stock=impact.safety_stock,
                    incoming_qty=impact.incoming_qty,
                    predicted_arrival_date=impact.predicted_arrival_date,
                    projected_runout_date=impact.projected_runout_date,
                    shortage_quantity=impact.shortage_quantity,
                    finished_units_at_risk=impact.finished_units_at_risk,
                    financial_exposure=impact.financial_exposure,
                )
            )

    def _po_summary(po: PurchaseOrder) -> PurchaseOrderSummary:
        out = PurchaseOrderSummary.model_validate(po)
        out.supplier_name = supplier_names.get(po.supplier_id)
        return out

    def _shipment_summary(shipment: Shipment) -> ShipmentSummary:
        out = ShipmentSummary.model_validate(shipment)
        out.supplier_name = supplier_names.get(shipment.supplier_id)
        return out

    def _component_summary(component: Component) -> ComponentSummary:
        out = ComponentSummary.model_validate(component)
        out.primary_supplier_name = supplier_names.get(component.primary_supplier_id)
        return out

    def _production_order_summary(order: ProductionOrder) -> ProductionOrderSummary:
        out = ProductionOrderSummary.model_validate(order)
        out.facility_name = facility_names.get(order.facility_id)
        out.risk_status = "at_risk" if order.id in at_risk_production_order_ids else "on_track"
        return out

    primary_event = await session.get(RiskEventORM, case.primary_event_id) if case.primary_event_id else None

    linked_event_ids = (
        (await session.execute(select(RiskCaseEvent.event_id).where(RiskCaseEvent.case_id == case_id)))
        .scalars()
        .all()
    )
    evidence_rows: list[RiskEventORM] = []
    if linked_event_ids:
        evidence_rows = list(
            (
                await session.execute(
                    select(RiskEventORM)
                    .where(RiskEventORM.id.in_(linked_event_ids))
                    .order_by(RiskEventORM.created_at.desc())
                )
            )
            .scalars()
            .all()
        )

    recommendations = (
        (await session.execute(select(Recommendation).where(Recommendation.case_id == case_id).order_by(Recommendation.id)))
        .scalars()
        .all()
    )
    component_ids = by_type.get("component", [])
    recommendation_out: list[RecommendationOut] = []
    for recommendation in recommendations:
        out = RecommendationOut.model_validate(recommendation)
        if recommendation.expected_delay_reduction_days > 0 and component_ids:
            sim_shortage, sim_exposure = await _simulate_impact(
                session, component_ids, recommendation.expected_delay_reduction_days
            )
            out = out.model_copy(
                update={"simulated_shortage_quantity": sim_shortage, "simulated_financial_exposure": sim_exposure}
            )
        recommendation_out.append(out)

    timeline_rows = (
        (
            await session.execute(
                select(RiskCaseTimelineEntry)
                .where(RiskCaseTimelineEntry.case_id == case_id)
                .order_by(RiskCaseTimelineEntry.created_at)
            )
        )
        .scalars()
        .all()
    )
    timeline_out = []
    for entry in timeline_rows:
        actor = await session.get(User, entry.actor_user_id) if entry.actor_user_id else None
        timeline_out.append(
            TimelineEntryOut(
                id=entry.id, entry_type=entry.entry_type,
                actor=UserSummary.model_validate(actor) if actor else None,
                description=entry.description, previous_value=entry.previous_value,
                new_value=entry.new_value, created_at=entry.created_at,
            )
        )

    summary = await _to_summary(session, case)
    return RiskCaseDetail(
        **summary.model_dump(),
        summary=case.summary,
        outcome_status=case.outcome_status,
        outcome_notes=case.outcome_notes,
        outcome_recorded_at=case.outcome_recorded_at,
        primary_event=RiskEvent.model_validate(primary_event, from_attributes=True) if primary_event else None,
        affected_suppliers=[SupplierSummary.model_validate(s) for s in suppliers],
        affected_components=[_component_summary(c) for c in components],
        affected_purchase_orders=[_po_summary(p) for p in purchase_orders],
        affected_shipments=[_shipment_summary(s) for s in shipments],
        affected_production_orders=[_production_order_summary(p) for p in production_orders],
        impacts=impacts,
        recommendations=recommendation_out,
        evidence=[RiskEvent.model_validate(e, from_attributes=True) for e in evidence_rows],
        timeline=timeline_out,
    )


@router.patch("/{case_id}", response_model=RiskCaseDetail)
async def update_case(
    case_id: int,
    request: CaseUpdateRequest,
    user: User = Depends(require_token),
    session: AsyncSession = Depends(get_session),
) -> RiskCaseDetail:
    case = await session.get(RiskCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="case not found")

    if request.status is not None:
        if request.status not in CASE_STATUSES:
            raise HTTPException(status_code=400, detail=f"invalid status, must be one of {CASE_STATUSES}")
        if request.status != case.status:
            session.add(
                RiskCaseTimelineEntry(
                    case_id=case.id, entry_type="status_changed", actor_user_id=user.id,
                    description=f"{user.name} changed status from {case.status} to {request.status}",
                    previous_value=case.status, new_value=request.status, created_at=datetime.now(UTC),
                )
            )
            case.status = request.status

    if request.outcome_status is not None:
        if request.outcome_status not in CASE_OUTCOME_STATUSES:
            raise HTTPException(
                status_code=400, detail=f"invalid outcome_status, must be one of {CASE_OUTCOME_STATUSES}"
            )
        if case.status in OPEN_CASE_STATUSES:
            raise HTTPException(
                status_code=400, detail="outcome can only be recorded on a resolved or dismissed case"
            )
        session.add(
            RiskCaseTimelineEntry(
                case_id=case.id, entry_type="outcome_recorded", actor_user_id=user.id,
                description=f"{user.name} recorded outcome: {request.outcome_status.replace('_', ' ')}"
                + (f" - {request.outcome_notes}" if request.outcome_notes else ""),
                previous_value=case.outcome_status, new_value=request.outcome_status, created_at=datetime.now(UTC),
            )
        )
        case.outcome_status = request.outcome_status
        case.outcome_notes = request.outcome_notes or ""
        case.outcome_recorded_at = datetime.now(UTC)

    if request.owner_user_id is not None and request.owner_user_id != case.owner_user_id:
        new_owner = await session.get(User, request.owner_user_id)
        if new_owner is None:
            raise HTTPException(status_code=404, detail="user not found")
        session.add(
            RiskCaseTimelineEntry(
                case_id=case.id, entry_type="owner_assigned", actor_user_id=user.id,
                description=f"{user.name} assigned case owner to {new_owner.name}",
                previous_value=str(case.owner_user_id), new_value=str(new_owner.id), created_at=datetime.now(UTC),
            )
        )
        case.owner_user_id = new_owner.id

    case.updated_at = datetime.now(UTC)
    await session.commit()
    return await get_case(case_id, session)


@router.post("/{case_id}/recommendations/{recommendation_id}", response_model=RecommendationOut)
async def select_recommendation(
    case_id: int,
    recommendation_id: int,
    request: RecommendationSelectRequest,
    user: User = Depends(require_token),
    session: AsyncSession = Depends(get_session),
) -> RecommendationOut:
    recommendation = await session.get(Recommendation, recommendation_id)
    if recommendation is None or recommendation.case_id != case_id:
        raise HTTPException(status_code=404, detail="recommendation not found on this case")
    if request.status not in ("proposed", "selected", "dismissed"):
        raise HTTPException(status_code=400, detail="status must be 'selected' or 'dismissed'")

    recommendation.status = request.status
    session.add(
        RiskCaseTimelineEntry(
            case_id=case_id, entry_type="recommendation_" + request.status, actor_user_id=user.id,
            description=f"{user.name} marked recommendation '{recommendation.action_type}' as {request.status}",
            previous_value=None, new_value=request.status, created_at=datetime.now(UTC),
        )
    )
    await session.commit()
    return RecommendationOut.model_validate(recommendation)
