from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.case_manager import handle_resolved_event
from app.core.entity_resolution import resolve_and_annotate
from app.models.cases import RiskCase, RiskCaseTimelineEntry
from app.models.events import RiskEventORM
from app.models.supply_chain import (
    Component,
    Facility,
    InventoryItem,
    ProductionOrder,
    ProductionOrderComponent,
    Supplier,
)


def _day(offset: int) -> date:
    return datetime.now(UTC).date() + timedelta(days=offset)


def _event(entity_type: str, entity_id: str, entity_name: str, severity: str, title: str, confidence: float, created_at: datetime) -> RiskEventORM:
    return RiskEventORM(
        id=str(uuid.uuid4()), source_pillar="nlp", entity_type=entity_type, entity_id=entity_id,
        entity_name=entity_name, severity=severity, title=title, description=title,
        confidence=confidence, raw_payload={}, created_at=created_at,
    )


async def _seed_scenario(session):
    supplier = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components", single_source=True, criticality="critical")
    facility = Facility(code="FAC-DAL", name="Dallas Assembly Plant")
    session.add_all([supplier, facility])
    await session.flush()

    component = Component(sku="SKU-4471", name="Control Module", criticality="critical", primary_supplier_id=supplier.id)
    session.add(component)
    await session.flush()

    session.add(
        InventoryItem(
            component_id=component.id, facility_id=facility.id,
            quantity_on_hand=150, quantity_allocated=50, safety_stock=200,
            updated_at=datetime.now(UTC),
        )
    )
    order = ProductionOrder(
        order_number="PROD-1934", finished_product="Actuator Assembly Line A", facility_id=facility.id,
        planned_qty=1200, planned_start_date=_day(1), planned_completion_date=_day(5),
        revenue_at_risk=266_000.0,
    )
    session.add(order)
    await session.flush()
    session.add(ProductionOrderComponent(production_order_id=order.id, component_id=component.id, qty_required=600))
    await session.commit()
    return supplier, facility, component


async def _run(session, event: RiskEventORM):
    session.add(event)
    await session.flush()
    match = await resolve_and_annotate(session, event)
    await handle_resolved_event(session, event, match)
    await session.commit()


async def _seed_low_stake_scenario(session):
    """A supplier/component with no single-source flag, no inventory, and no
    production demand - i.e. a warning-severity event here carries no
    computable business impact and isn't a structural risk either."""
    supplier = Supplier(code="SUP-ACME", name="Acme Components", single_source=False, criticality="standard")
    session.add(supplier)
    await session.flush()
    component = Component(sku="SKU-2210", name="Precision Bearing Assembly", primary_supplier_id=supplier.id)
    session.add(component)
    await session.commit()
    return supplier, component


@pytest.mark.asyncio
async def test_second_matched_event_attaches_to_existing_case_instead_of_creating_new_one(db_session):
    await _seed_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "warning",
        "Labor unrest reported", 0.7, datetime.now(UTC) - timedelta(days=2),
    ))
    await _run(db_session, _event(
        "sku", "SKU-4471", "Control Module", "critical",
        "SKU-4471 delay forecast crosses critical threshold", 0.9, datetime.now(UTC) - timedelta(days=1),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1
    assert cases[0].severity == "critical"


@pytest.mark.asyncio
async def test_facility_only_event_does_not_reset_financial_exposure(db_session):
    """Regression test: a later event whose own chain touches no components
    (e.g. a facility-only Vision event) must not wipe out financial exposure
    already computed from an earlier component/supplier-matched event."""
    await _seed_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "critical",
        "Northbridge Components confirms Monterrey Plant 2 shutdown", 0.9,
        datetime.now(UTC) - timedelta(days=2),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1
    assert cases[0].financial_exposure > 0

    await _run(db_session, _event(
        "facility", "FAC-DAL", "Dallas Assembly Plant", "warning",
        "Object count threshold exceeded in receiving zone B", 0.74,
        datetime.now(UTC) - timedelta(hours=1),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1, "facility event should attach to the existing case, not open a new one"
    assert cases[0].financial_exposure > 0, "financial exposure must not be reset by a facility-only event"


@pytest.mark.asyncio
async def test_info_severity_event_does_not_create_a_case(db_session):
    await _seed_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "info",
        "Routine supplier check-in", 0.6, datetime.now(UTC),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert cases == []


@pytest.mark.asyncio
async def test_unmatched_event_does_not_create_a_case(db_session):
    await _seed_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-DOES-NOT-EXIST", "Ghost Supplier", "critical",
        "Something happened to a supplier we don't know", 0.9, datetime.now(UTC),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert cases == []


@pytest.mark.asyncio
async def test_warning_event_with_no_business_stake_does_not_create_a_case(db_session):
    """A matched, warning-severity event on a non-single-source supplier with
    no computable financial/shortage impact shouldn't open a case - a real
    business using this platform shouldn't have to triage $0-impact noise."""
    await _seed_low_stake_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-ACME", "Acme Components", "warning",
        "Weather advisory issued for regional freight corridor", 0.6, datetime.now(UTC),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert cases == []


@pytest.mark.asyncio
async def test_critical_event_with_no_business_stake_still_creates_a_case(db_session):
    """Critical severity alone is still enough to warrant a case, even
    without a computable dollar impact yet - severity is itself a signal."""
    await _seed_low_stake_scenario(db_session)

    await _run(db_session, _event(
        "supplier", "SUP-ACME", "Acme Components", "critical",
        "Acme Components facility fire reported", 0.9, datetime.now(UTC),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1


@pytest.mark.asyncio
async def test_repeated_event_title_does_not_spam_the_timeline(db_session):
    """A forecast re-confirming the same threshold breach over and over
    should stay linked as evidence but only earn one timeline entry, not one
    per repeat - otherwise the audit trail drowns in noise."""
    await _seed_scenario(db_session)

    # A first, different event opens the case (that becomes the "case_created"
    # entry) - then the same forecast title repeats several times afterward.
    await _run(db_session, _event(
        "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "warning",
        "Labor unrest reported near Monterrey Plant 2", 0.7, datetime.now(UTC) - timedelta(minutes=10),
    ))
    for i in range(4):
        await _run(db_session, _event(
            "sku", "SKU-4471", "Control Module", "warning",
            "Delay-risk forecast elevated for SKU-4471", 0.72 + i * 0.01, datetime.now(UTC) - timedelta(minutes=8 - i),
        ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1
    case_id = cases[0].id

    linked_entries = (
        await db_session.execute(
            select(RiskCaseTimelineEntry).where(
                RiskCaseTimelineEntry.case_id == case_id, RiskCaseTimelineEntry.entry_type == "event_linked"
            )
        )
    ).scalars().all()
    assert len(linked_entries) == 1, "the repeated title should only produce one timeline entry"


@pytest.mark.asyncio
async def test_severity_escalation_always_logged_even_with_repeated_title(db_session):
    """A severity change is meaningful even if the title repeats verbatim -
    it should never be suppressed by the title-dedup logic."""
    await _seed_scenario(db_session)

    await _run(db_session, _event(
        "sku", "SKU-4471", "Control Module", "warning",
        "SKU-4471 delay forecast crosses threshold", 0.7, datetime.now(UTC) - timedelta(minutes=5),
    ))
    await _run(db_session, _event(
        "sku", "SKU-4471", "Control Module", "critical",
        "SKU-4471 delay forecast crosses threshold", 0.85, datetime.now(UTC),
    ))

    cases = (await db_session.execute(select(RiskCase))).scalars().all()
    assert len(cases) == 1
    assert cases[0].severity == "critical"

    escalations = (
        await db_session.execute(
            select(RiskCaseTimelineEntry).where(
                RiskCaseTimelineEntry.case_id == cases[0].id, RiskCaseTimelineEntry.entry_type == "severity_escalated"
            )
        )
    ).scalars().all()
    assert len(escalations) == 1
