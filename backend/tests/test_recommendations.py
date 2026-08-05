from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.core.impact import ComponentImpact, ProductionOrderExposure
from app.core.recommendations import generate_recommendations
from app.models.cases import Recommendation, RiskCase
from app.models.supply_chain import Component, Supplier, SupplierComponent


def _make_case() -> RiskCase:
    return RiskCase(
        case_number="CASE-TEST", title="t", summary="s", severity="critical", status="new",
        confidence=0.9, priority_score=0.0, financial_exposure=0.0,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


def _impact_with_shortage() -> ComponentImpact:
    return ComponentImpact(
        component_id=1, sku="SKU-4471", name="Control Module",
        quantity_on_hand=150, quantity_allocated=50, quantity_available=100, safety_stock=200,
        incoming_qty=4000, predicted_arrival_date=None, projected_runout_date=None,
        shortage_start_date=None, shortage_quantity=500,
        affected_production_orders=[
            ProductionOrderExposure(1, "PROD-1934", "Actuator Assembly A", 1200, datetime.now(UTC).date(), 266_000.0)
        ],
    )


@pytest.mark.asyncio
async def test_generates_expedite_and_reallocate_when_shortage_exists(db_session):
    supplier = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components", single_source=True)
    db_session.add(supplier)
    await db_session.flush()
    component = Component(sku="SKU-4471", name="Control Module", primary_supplier_id=supplier.id)
    db_session.add(component)
    await db_session.flush()

    case = _make_case()
    db_session.add(case)
    await db_session.flush()

    await generate_recommendations(
        db_session, case, [_impact_with_shortage()], supplier=supplier, component=component
    )
    await db_session.commit()

    rows = (await db_session.execute(select(Recommendation).where(Recommendation.case_id == case.id))).scalars().all()
    action_types = {r.action_type for r in rows}

    assert "expedite_full_shipment" in action_types
    assert "expedite_partial_shipment" in action_types
    assert "reallocate_inventory" in action_types
    assert "reschedule_production" in action_types
    assert "contact_supplier" in action_types
    assert "continue_monitoring" in action_types


@pytest.mark.asyncio
async def test_no_expedite_recommendations_when_no_shortage(db_session):
    case = _make_case()
    case.confidence = 0.9
    db_session.add(case)
    await db_session.flush()

    no_shortage_impact = ComponentImpact(
        component_id=1, sku="SKU-2210", name="Precision Bearing Assembly",
        quantity_on_hand=3000, quantity_allocated=1500, quantity_available=1500, safety_stock=1000,
        incoming_qty=4000, predicted_arrival_date=None, projected_runout_date=None,
        shortage_start_date=None, shortage_quantity=0, affected_production_orders=[],
    )

    await generate_recommendations(db_session, case, [no_shortage_impact], supplier=None, component=None)
    await db_session.commit()

    rows = (await db_session.execute(select(Recommendation).where(Recommendation.case_id == case.id))).scalars().all()
    action_types = {r.action_type for r in rows}

    assert "expedite_full_shipment" not in action_types
    assert "reallocate_inventory" not in action_types
    assert "continue_monitoring" in action_types


@pytest.mark.asyncio
async def test_review_alternate_supplier_only_when_alternates_exist(db_session):
    supplier = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components", single_source=True)
    db_session.add(supplier)
    await db_session.flush()
    component = Component(sku="SKU-4471", name="Control Module", primary_supplier_id=supplier.id)
    db_session.add(component)
    await db_session.flush()

    case = _make_case()
    db_session.add(case)
    await db_session.flush()

    await generate_recommendations(
        db_session, case, [_impact_with_shortage()], supplier=supplier, component=component
    )
    await db_session.commit()
    rows = (await db_session.execute(select(Recommendation).where(Recommendation.case_id == case.id))).scalars().all()
    assert "review_alternate_supplier" not in {r.action_type for r in rows}

    alternate = Supplier(code="SUP-MERIDIAN", name="Meridian Precision Manufacturing")
    db_session.add(alternate)
    await db_session.flush()
    db_session.add(
        SupplierComponent(supplier_id=alternate.id, component_id=component.id, is_alternate=True, lead_time_days=11)
    )
    await db_session.commit()

    case2 = _make_case()
    case2.case_number = "CASE-TEST-2"
    db_session.add(case2)
    await db_session.flush()
    await generate_recommendations(
        db_session, case2, [_impact_with_shortage()], supplier=supplier, component=component
    )
    await db_session.commit()
    rows2 = (await db_session.execute(select(Recommendation).where(Recommendation.case_id == case2.id))).scalars().all()
    assert "review_alternate_supplier" in {r.action_type for r in rows2}
