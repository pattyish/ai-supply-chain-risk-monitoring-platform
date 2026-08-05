"""Turns a resolved risk event into a managed Risk Case (doc §15): dedups
against any already-open case for the same underlying record instead of
opening a new one every time, links the full affected supply-chain chain
(§4's Supplier -> Component -> PO -> Shipment -> Production Order spine),
recomputes business impact, (re)generates recommendations, and appends an
audit-timeline entry for every step - so the case detail page always has a
"what happened and why" trail, not just a snapshot.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.entity_resolution import MATCHED, MatchResult
from app.core.impact import ComponentImpact, compute_component_impact
from app.core.recommendations import generate_recommendations
from app.models.cases import (
    OPEN_CASE_STATUSES,
    RiskCase,
    RiskCaseAffectedRecord,
    RiskCaseEvent,
    RiskCaseTimelineEntry,
)
from app.models.events import RiskEventORM
from app.models.supply_chain import (
    Component,
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderLine,
    Shipment,
    ShipmentLine,
    Supplier,
)

logger = logging.getLogger("signalone.case_manager")

SEVERITY_WEIGHT: dict[str, int] = {"info": 1, "warning": 5, "critical": 10}
CRITICALITY_MULTIPLIER: dict[str, float] = {"critical": 1.5, "standard": 1.0}
MATCH_CONFIDENCE: dict[str, float] = {MATCHED: 1.0, "needs_confirmation": 0.6}

# Below this severity, an event contributes evidence but isn't itself
# significant enough to open a new case (still gets linked if a case for the
# same record already exists via the caller's own severity filter upstream).
CASE_WORTHY_SEVERITIES = ("warning", "critical")


@dataclass
class AffectedChain:
    supplier_id: int | None = None
    component_ids: list[int] = field(default_factory=list)
    purchase_order_ids: list[int] = field(default_factory=list)
    shipment_ids: list[int] = field(default_factory=list)
    facility_id: int | None = None


async def _resolve_affected_chain(session: AsyncSession, table: str, record_id: int) -> AffectedChain:
    chain = AffectedChain()

    if table == "supplier":
        chain.supplier_id = record_id
        chain.component_ids = list(
            (await session.execute(select(Component.id).where(Component.primary_supplier_id == record_id)))
            .scalars()
            .all()
        )
        chain.purchase_order_ids = list(
            (
                await session.execute(
                    select(PurchaseOrder.id).where(
                        PurchaseOrder.supplier_id == record_id, PurchaseOrder.status == "open"
                    )
                )
            )
            .scalars()
            .all()
        )
        chain.shipment_ids = list(
            (
                await session.execute(
                    select(Shipment.id).where(Shipment.supplier_id == record_id, Shipment.actual_arrival.is_(None))
                )
            )
            .scalars()
            .all()
        )
    elif table == "component":
        chain.component_ids = [record_id]
        component = await session.get(Component, record_id)
        chain.supplier_id = component.primary_supplier_id if component else None
        chain.purchase_order_ids = list(
            (
                await session.execute(
                    select(PurchaseOrderLine.po_id)
                    .join(PurchaseOrder, PurchaseOrderLine.po_id == PurchaseOrder.id)
                    .where(PurchaseOrderLine.component_id == record_id, PurchaseOrder.status == "open")
                )
            )
            .scalars()
            .all()
        )
        chain.shipment_ids = list(
            (
                await session.execute(
                    select(ShipmentLine.shipment_id)
                    .join(Shipment, ShipmentLine.shipment_id == Shipment.id)
                    .where(ShipmentLine.component_id == record_id, Shipment.actual_arrival.is_(None))
                )
            )
            .scalars()
            .all()
        )
    elif table == "facility":
        chain.facility_id = record_id
    elif table == "shipment":
        chain.shipment_ids = [record_id]
        shipment = await session.get(Shipment, record_id)
        if shipment is not None:
            chain.supplier_id = shipment.supplier_id
            chain.component_ids = list(
                (
                    await session.execute(
                        select(ShipmentLine.component_id).where(ShipmentLine.shipment_id == record_id)
                    )
                )
                .scalars()
                .all()
            )

    # Also link the internal facility a resolved component is stocked/produced
    # at, so a Vision facility-congestion event later can find and attach to
    # the same case instead of always opening a new one (doc §12).
    if chain.facility_id is None and chain.component_ids:
        chain.facility_id = (
            await session.execute(
                select(InventoryItem.facility_id).where(InventoryItem.component_id.in_(chain.component_ids))
            )
        ).scalars().first()

    return chain


async def _next_case_number(session: AsyncSession) -> str:
    count = (await session.execute(select(func.count()).select_from(RiskCase))).scalar_one()
    return f"CASE-{count + 1:04d}"


def _compute_priority_score(
    *,
    severity: str,
    confidence: float,
    match_status: str,
    criticality: str,
    single_source: bool,
    impacts: list[ComponentImpact],
    due_date: date | None,
) -> float:
    base = SEVERITY_WEIGHT.get(severity, 1) * 10 * confidence * MATCH_CONFIDENCE.get(match_status, 0.5)
    base *= CRITICALITY_MULTIPLIER.get(criticality, 1.0)

    if single_source:
        base += 20

    shortage_qty = sum(i.shortage_quantity for i in impacts)
    base += min(shortage_qty / 50, 20)

    production_orders_affected = sum(len(i.affected_production_orders) for i in impacts)
    base += production_orders_affected * 5

    financial_exposure = sum(i.financial_exposure for i in impacts)
    base += min(financial_exposure / 10_000, 30)

    if due_date is not None:
        time_remaining_days = (due_date - datetime.now(UTC).date()).days
        base += max(0, 14 - time_remaining_days)

    return round(base, 1)


async def _link_affected_records(session: AsyncSession, case: RiskCase, chain: AffectedChain) -> None:
    # Query directly rather than via `case.affected_records` - accessing an
    # unloaded relationship attribute here would trigger an implicit lazy
    # load, which raises under the async session (no greenlet context).
    existing_rows = (
        await session.execute(select(RiskCaseAffectedRecord).where(RiskCaseAffectedRecord.case_id == case.id))
    ).scalars().all()
    existing = {(r.record_type, r.record_id) for r in existing_rows}

    def _add(record_type: str, record_id: int | None) -> None:
        if record_id is not None and (record_type, record_id) not in existing:
            session.add(RiskCaseAffectedRecord(case_id=case.id, record_type=record_type, record_id=record_id))
            existing.add((record_type, record_id))

    _add("supplier", chain.supplier_id)
    _add("facility", chain.facility_id)
    for cid in chain.component_ids:
        _add("component", cid)
    for pid in chain.purchase_order_ids:
        _add("purchase_order", pid)
    for sid in chain.shipment_ids:
        _add("shipment", sid)
    for impact in await _impacts_for_chain(session, chain):
        for order in impact.affected_production_orders:
            _add("production_order", order.production_order_id)


async def _impacts_for_chain(session: AsyncSession, chain: AffectedChain) -> list[ComponentImpact]:
    impacts = []
    for component_id in chain.component_ids:
        impact = await compute_component_impact(session, component_id)
        if impact is not None:
            impacts.append(impact)
    return impacts


def _log_timeline(
    session: AsyncSession,
    case: RiskCase,
    entry_type: str,
    description: str,
    previous_value: str | None = None,
    new_value: str | None = None,
) -> None:
    session.add(
        RiskCaseTimelineEntry(
            case_id=case.id,
            entry_type=entry_type,
            actor_user_id=None,
            description=description,
            previous_value=previous_value,
            new_value=new_value,
            created_at=datetime.now(UTC),
        )
    )


async def _case_component_ids(session: AsyncSession, case_id: int) -> list[int]:
    stmt = select(RiskCaseAffectedRecord.record_id).where(
        RiskCaseAffectedRecord.case_id == case_id, RiskCaseAffectedRecord.record_type == "component"
    )
    return list((await session.execute(stmt)).scalars().all())


async def _case_has_event_title(session: AsyncSession, case_id: int, title: str) -> bool:
    """Whether a prior event with this exact title is already linked to the
    case - used to stop the timeline from repeating the same corroborating
    signal over and over (e.g. a forecast re-confirming the same threshold
    breach every polling cycle). The event itself is still always linked as
    evidence; this only decides whether it earns its own timeline row."""
    stmt = (
        select(func.count())
        .select_from(RiskCaseEvent)
        .join(RiskEventORM, RiskEventORM.id == RiskCaseEvent.event_id)
        .where(RiskCaseEvent.case_id == case_id, RiskEventORM.title == title)
    )
    return (await session.execute(stmt)).scalar_one() > 0


def _has_material_business_stake(
    *, severity: str, supplier: Supplier | None, impacts: list[ComponentImpact]
) -> bool:
    """Gates whether an event is worth opening a *new* case for. A business
    running this platform doesn't want to triage cases that carry no real
    stake - only genuinely critical signals, signals with computed financial/
    shortage impact, or a single-source supplier (structural risk regardless
    of today's numbers) justify a new case. Attaching evidence to an
    *existing* case is unaffected by this gate - only new-case creation is."""
    if severity == "critical":
        return True
    if any(i.financial_exposure > 0 or i.shortage_quantity > 0 for i in impacts):
        return True
    return bool(supplier and supplier.single_source)


async def handle_resolved_event(
    session: AsyncSession, event_row: RiskEventORM, match: MatchResult
) -> RiskCase | None:
    """Called after an event has been persisted and resolved. Creates or
    updates a Risk Case when the event is severity-worthy and matched to a
    real record; returns None (and creates nothing) otherwise.

    Impact/priority are always recomputed from the FULL set of components
    linked to the case so far (not just the current event's own chain) -
    otherwise a later event whose chain happens to touch fewer components
    (e.g. a facility-only Vision event) would wipe out a previously computed
    financial exposure instead of merely adding to the picture.
    """
    if match.table is None or match.record_id is None:
        return None
    if event_row.severity not in CASE_WORTHY_SEVERITIES:
        return None

    chain = await _resolve_affected_chain(session, match.table, match.record_id)
    supplier = await session.get(Supplier, chain.supplier_id) if chain.supplier_id else None
    primary_component = await session.get(Component, chain.component_ids[0]) if chain.component_ids else None

    existing_case = await _find_open_case(session, match.table, match.record_id)
    now = datetime.now(UTC)
    is_new = existing_case is None

    if is_new:
        chain_impacts = await _impacts_for_chain(session, chain)
        if not _has_material_business_stake(severity=event_row.severity, supplier=supplier, impacts=chain_impacts):
            logger.info("skipping case creation for event %s - no material business stake", event_row.id)
            return None

    if existing_case is not None:
        case = existing_case
    else:
        case_number = await _next_case_number(session)
        subject_name = (
            primary_component.name if primary_component else (supplier.name if supplier else event_row.entity_name)
        )
        case = RiskCase(
            case_number=case_number,
            title=event_row.title,
            summary=(
                f"{event_row.description} Detected via {event_row.source_pillar} monitoring, affecting "
                f"{subject_name}."
            ),
            severity=event_row.severity,
            status="new",
            owner_user_id=None,
            due_date=None,
            primary_event_id=event_row.id,
            financial_exposure=0.0,
            confidence=event_row.confidence,
            priority_score=0.0,
            created_at=now,
            updated_at=now,
        )
        session.add(case)
        await session.flush()
        _log_timeline(session, case, "case_created", f"Case opened from event: {event_row.title}")

    if not is_new:
        already_seen = await _case_has_event_title(session, case.id, event_row.title)
        session.add(RiskCaseEvent(case_id=case.id, event_id=event_row.id))

        severity_increased = SEVERITY_WEIGHT.get(event_row.severity, 0) > SEVERITY_WEIGHT.get(case.severity, 0)
        if severity_increased:
            _log_timeline(
                session, case, "severity_escalated",
                f"Case severity escalated from {case.severity} to {event_row.severity} "
                f"following new event: {event_row.title}",
                previous_value=case.severity, new_value=event_row.severity,
            )
            case.severity = event_row.severity
        elif not already_seen:
            # First time we've seen this exact signal - worth a timeline row.
            # A repeat of an already-logged title is still linked as evidence
            # above, it just doesn't earn its own timeline entry - otherwise a
            # forecast re-confirming the same threshold breach every polling
            # cycle would drown out the entries that actually mean something.
            _log_timeline(session, case, "event_linked", f"New event linked: {event_row.title}")
        case.confidence = max(case.confidence, event_row.confidence)
    else:
        session.add(RiskCaseEvent(case_id=case.id, event_id=event_row.id))

    await _link_affected_records(session, case, chain)
    await session.flush()

    all_component_ids = await _case_component_ids(session, case.id)
    impacts: list[ComponentImpact] = []
    for component_id in all_component_ids:
        impact = await compute_component_impact(session, component_id)
        if impact is not None:
            impacts.append(impact)

    financial_exposure = sum(i.financial_exposure for i in impacts)
    earliest_runout = min(
        (i.projected_runout_date for i in impacts if i.projected_runout_date is not None), default=None
    )
    due_date = (earliest_runout - timedelta(days=3)) if earliest_runout else None
    case.financial_exposure = financial_exposure
    case.due_date = due_date
    case.priority_score = _compute_priority_score(
        severity=case.severity,
        confidence=case.confidence,
        match_status=match.status,
        criticality=(primary_component.criticality if primary_component else "standard"),
        single_source=bool(supplier and supplier.single_source),
        impacts=impacts,
        due_date=due_date,
    )
    case.updated_at = now

    if is_new:
        await generate_recommendations(session, case, impacts, supplier=supplier, component=primary_component)
        _log_timeline(session, case, "recommendations_generated", "Initial recommendations generated")

    await session.flush()
    logger.info("%s case %s for event %s", "created new" if is_new else "updated", case.case_number, event_row.id)
    return case


async def _find_open_case(session: AsyncSession, table: str, record_id: int) -> RiskCase | None:
    stmt = (
        select(RiskCase)
        .join(RiskCaseAffectedRecord, RiskCaseAffectedRecord.case_id == RiskCase.id)
        .where(
            RiskCaseAffectedRecord.record_type == table,
            RiskCaseAffectedRecord.record_id == record_id,
            RiskCase.status.in_(OPEN_CASE_STATUSES),
        )
        .order_by(RiskCase.created_at.desc())
    )
    return (await session.execute(stmt)).scalars().first()
