from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.impact import compute_component_impact
from app.models.supply_chain import (
    Component,
    Facility,
    InventoryItem,
    ProductionOrder,
    ProductionOrderComponent,
    Shipment,
    ShipmentLine,
    Supplier,
)


def _day(offset: int) -> date:
    return datetime.now(UTC).date() + timedelta(days=offset)


@pytest.mark.asyncio
async def test_runout_and_financial_exposure_match_expected_scenario(db_session):
    supplier = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components")
    facility = Facility(code="FAC-DAL", name="Dallas Assembly Plant")
    db_session.add_all([supplier, facility])
    await db_session.flush()

    component = Component(sku="SKU-4471", name="Control Module", primary_supplier_id=supplier.id)
    db_session.add(component)
    await db_session.flush()

    db_session.add(
        InventoryItem(
            component_id=component.id, facility_id=facility.id,
            quantity_on_hand=150, quantity_allocated=50, safety_stock=200,
            incoming_qty=4000, updated_at=datetime.now(UTC),
        )
    )

    shipment = Shipment(
        shipment_number="CN-24810", supplier_id=supplier.id,
        expected_arrival=_day(11), predicted_arrival=_day(21),
        last_update_time=datetime.now(UTC),
    )
    db_session.add(shipment)
    await db_session.flush()
    db_session.add(ShipmentLine(shipment_id=shipment.id, component_id=component.id, quantity=4000))

    order_1934 = ProductionOrder(
        order_number="PROD-1934", finished_product="Actuator Assembly Line A", facility_id=facility.id,
        planned_qty=1200, planned_start_date=_day(14), planned_completion_date=_day(18),
        revenue_at_risk=266_000.0,
    )
    order_1941 = ProductionOrder(
        order_number="PROD-1941", finished_product="Actuator Assembly Line B", facility_id=facility.id,
        planned_qty=2000, planned_start_date=_day(20), planned_completion_date=_day(25),
        revenue_at_risk=444_000.0,
    )
    db_session.add_all([order_1934, order_1941])
    await db_session.flush()
    db_session.add_all(
        [
            ProductionOrderComponent(production_order_id=order_1934.id, component_id=component.id, qty_required=600),
            ProductionOrderComponent(production_order_id=order_1941.id, component_id=component.id, qty_required=1400),
        ]
    )
    await db_session.commit()

    impact = await compute_component_impact(db_session, component.id)

    assert impact is not None
    assert impact.quantity_available == 100
    assert impact.shortage_quantity == 500
    assert impact.projected_runout_date == _day(14)
    assert impact.finished_units_at_risk == 3200
    assert impact.financial_exposure == 710_000.0
    assert {o.order_number for o in impact.affected_production_orders} == {"PROD-1934", "PROD-1941"}


@pytest.mark.asyncio
async def test_no_shortage_when_inventory_covers_demand(db_session):
    facility = Facility(code="FAC-LAX", name="Los Angeles Distribution Center")
    db_session.add(facility)
    await db_session.flush()

    component = Component(sku="SKU-2210", name="Precision Bearing Assembly")
    db_session.add(component)
    await db_session.flush()

    db_session.add(
        InventoryItem(
            component_id=component.id, facility_id=facility.id,
            quantity_on_hand=3000, quantity_allocated=1500, safety_stock=1000,
            updated_at=datetime.now(UTC),
        )
    )
    order = ProductionOrder(
        order_number="PROD-2010", finished_product="Bearing Kit C", facility_id=facility.id,
        planned_qty=500, planned_start_date=_day(3), planned_completion_date=_day(6),
        revenue_at_risk=60_000.0,
    )
    db_session.add(order)
    await db_session.flush()
    db_session.add(ProductionOrderComponent(production_order_id=order.id, component_id=component.id, qty_required=800))
    await db_session.commit()

    impact = await compute_component_impact(db_session, component.id)

    assert impact is not None
    assert impact.shortage_quantity == 0
    assert impact.projected_runout_date is None
    assert impact.affected_production_orders == []
    assert impact.financial_exposure == 0.0


@pytest.mark.asyncio
async def test_unknown_component_returns_none(db_session):
    impact = await compute_component_impact(db_session, 999_999)
    assert impact is None


async def _seed_shortage_scenario(session) -> int:
    """Same shape as the module's baseline scenario (150 on hand, 4000 units
    inbound on day 21, a day-14 and a day-20 demand) - reused by the what-if
    tests below to isolate the effect of `delay_reduction_days` alone."""
    supplier = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components")
    facility = Facility(code="FAC-DAL", name="Dallas Assembly Plant")
    session.add_all([supplier, facility])
    await session.flush()

    component = Component(sku="SKU-4471", name="Control Module", primary_supplier_id=supplier.id)
    session.add(component)
    await session.flush()

    session.add(
        InventoryItem(
            component_id=component.id, facility_id=facility.id,
            quantity_on_hand=150, quantity_allocated=50, safety_stock=200,
            updated_at=datetime.now(UTC),
        )
    )
    shipment = Shipment(
        shipment_number="CN-24810", supplier_id=supplier.id,
        expected_arrival=_day(11), predicted_arrival=_day(21),
        last_update_time=datetime.now(UTC),
    )
    session.add(shipment)
    await session.flush()
    session.add(ShipmentLine(shipment_id=shipment.id, component_id=component.id, quantity=4000))

    order_1934 = ProductionOrder(
        order_number="PROD-1934", finished_product="Actuator Assembly Line A", facility_id=facility.id,
        planned_qty=1200, planned_start_date=_day(14), planned_completion_date=_day(18),
        revenue_at_risk=266_000.0,
    )
    order_1941 = ProductionOrder(
        order_number="PROD-1941", finished_product="Actuator Assembly Line B", facility_id=facility.id,
        planned_qty=2000, planned_start_date=_day(20), planned_completion_date=_day(25),
        revenue_at_risk=444_000.0,
    )
    session.add_all([order_1934, order_1941])
    await session.flush()
    session.add_all(
        [
            ProductionOrderComponent(production_order_id=order_1934.id, component_id=component.id, qty_required=600),
            ProductionOrderComponent(production_order_id=order_1941.id, component_id=component.id, qty_required=1400),
        ]
    )
    await session.commit()
    return component.id


@pytest.mark.asyncio
async def test_delay_reduction_that_does_not_beat_the_shortage_date_changes_nothing(db_session):
    """A what-if simulation only helps if the shipment arrives *before* the
    first demand event it needs to cover - a partial pull-in that still lands
    after day 14 leaves the same shortage/exposure as the baseline."""
    component_id = await _seed_shortage_scenario(db_session)

    baseline = await compute_component_impact(db_session, component_id)
    simulated = await compute_component_impact(db_session, component_id, delay_reduction_days=3)

    assert simulated is not None and baseline is not None
    assert simulated.shortage_quantity == baseline.shortage_quantity == 500
    assert simulated.financial_exposure == baseline.financial_exposure == 710_000.0


@pytest.mark.asyncio
async def test_delay_reduction_that_beats_the_shortage_date_clears_it(db_session):
    """Pulling the shipment in by exactly the 7 days needed to land on/before
    day 14 (the first demand event) should fully clear the shortage and
    exposure - this is what a case's "expedite" recommendation is simulating."""
    component_id = await _seed_shortage_scenario(db_session)

    simulated = await compute_component_impact(db_session, component_id, delay_reduction_days=7)

    assert simulated is not None
    assert simulated.shortage_quantity == 0
    assert simulated.financial_exposure == 0.0
    assert simulated.affected_production_orders == []


@pytest.mark.asyncio
async def test_delay_reduction_never_pulls_arrival_before_today(db_session):
    """An unrealistically large delay reduction shouldn't simulate the
    shipment arriving in the past - it floors at today."""
    component_id = await _seed_shortage_scenario(db_session)

    simulated = await compute_component_impact(db_session, component_id, delay_reduction_days=365)

    assert simulated is not None
    assert simulated.predicted_arrival_date == _day(0)
