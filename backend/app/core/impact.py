"""Business-impact calculation (doc §14: inventory runout) and §17's broader
"what's affected, how much, how soon" assessment.

The runout calculation walks a component's known future timeline - inbound
`ShipmentLine` quantities (on their **predicted**, not planned, arrival date)
and outbound `ProductionOrderComponent` demand (on each order's planned start
date) - forward from today, and finds the first date at which projected
available quantity would go negative. That date is the projected runout date;
production orders whose demand falls on/after it are "affected", and their
`revenue_at_risk` is summed into the case's financial exposure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.forecasts import ForecastORM
from app.models.supply_chain import (
    Component,
    InventoryItem,
    ProductionOrder,
    ProductionOrderComponent,
    Shipment,
    ShipmentLine,
)


@dataclass
class ProductionOrderExposure:
    production_order_id: int
    order_number: str
    finished_product: str
    planned_qty: int
    planned_start_date: date
    revenue_at_risk: float


@dataclass
class ComponentImpact:
    component_id: int
    sku: str
    name: str
    quantity_on_hand: int
    quantity_allocated: int
    quantity_available: int
    safety_stock: int
    incoming_qty: int
    predicted_arrival_date: date | None
    projected_runout_date: date | None
    shortage_start_date: date | None
    shortage_quantity: int
    affected_production_orders: list[ProductionOrderExposure] = field(default_factory=list)

    @property
    def finished_units_at_risk(self) -> int:
        return sum(o.planned_qty for o in self.affected_production_orders)

    @property
    def financial_exposure(self) -> float:
        return round(sum(o.revenue_at_risk for o in self.affected_production_orders), 2)


def _today() -> date:
    return datetime.now(UTC).date()


async def compute_component_impact(
    session: AsyncSession, component_id: int, *, delay_reduction_days: float = 0.0
) -> ComponentImpact | None:
    """`delay_reduction_days` is the what-if lever: pass the
    `expected_delay_reduction_days` of a candidate recommendation to see the
    impact *if that recommendation were adopted*, instead of the current
    baseline. It shifts every incoming shipment's predicted arrival earlier
    (never before today) before walking the same supply/demand timeline."""
    component = await session.get(Component, component_id)
    if component is None:
        return None

    inventory_rows = (
        await session.execute(select(InventoryItem).where(InventoryItem.component_id == component_id))
    ).scalars().all()
    quantity_on_hand = sum(row.quantity_on_hand for row in inventory_rows)
    quantity_allocated = sum(row.quantity_allocated for row in inventory_rows)
    quantity_available = quantity_on_hand - quantity_allocated

    incoming_stmt = (
        select(ShipmentLine, Shipment)
        .join(Shipment, ShipmentLine.shipment_id == Shipment.id)
        .where(ShipmentLine.component_id == component_id, Shipment.actual_arrival.is_(None))
    )
    incoming_rows = (await session.execute(incoming_stmt)).all()
    incoming_qty = sum(line.quantity for line, _ in incoming_rows)

    today = _today()
    reduction = timedelta(days=int(round(delay_reduction_days))) if delay_reduction_days else timedelta(0)

    def _arrival(shp: Shipment) -> date:
        return max(shp.predicted_arrival - reduction, today)

    predicted_arrival_date = min((_arrival(shp) for _, shp in incoming_rows), default=None)

    demand_stmt = (
        select(ProductionOrderComponent, ProductionOrder)
        .join(ProductionOrder, ProductionOrderComponent.production_order_id == ProductionOrder.id)
        .where(ProductionOrderComponent.component_id == component_id)
        .order_by(ProductionOrder.planned_start_date)
    )
    demand_rows = (await session.execute(demand_stmt)).all()

    # Build a combined, date-ordered timeline of supply (+) and demand (-).
    timeline: list[tuple[date, int, ProductionOrder | None]] = [
        (_arrival(shp), line.quantity, None) for line, shp in incoming_rows
    ]
    timeline += [
        (order.planned_start_date, -poc.qty_required, order) for poc, order in demand_rows
    ]
    timeline.sort(key=lambda row: row[0])

    running = quantity_available
    shortage_start_date: date | None = None
    shortage_quantity = 0
    affected_orders: list[ProductionOrderExposure] = []
    breached = False

    for event_date, delta, order in timeline:
        running += delta
        if running < 0 and not breached:
            breached = True
            shortage_start_date = event_date
            shortage_quantity = -running
        if breached and order is not None:
            affected_orders.append(
                ProductionOrderExposure(
                    production_order_id=order.id,
                    order_number=order.order_number,
                    finished_product=order.finished_product,
                    planned_qty=order.planned_qty,
                    planned_start_date=order.planned_start_date,
                    revenue_at_risk=order.revenue_at_risk,
                )
            )

    return ComponentImpact(
        component_id=component.id,
        sku=component.sku,
        name=component.name,
        quantity_on_hand=quantity_on_hand,
        quantity_allocated=quantity_allocated,
        quantity_available=quantity_available,
        safety_stock=max((row.safety_stock for row in inventory_rows), default=0),
        incoming_qty=incoming_qty,
        predicted_arrival_date=predicted_arrival_date,
        projected_runout_date=shortage_start_date,
        shortage_start_date=shortage_start_date,
        shortage_quantity=shortage_quantity,
        affected_production_orders=affected_orders,
    )


async def get_latest_forecast(session: AsyncSession, subject_type: str, subject_id: str) -> ForecastORM | None:
    stmt = (
        select(ForecastORM)
        .where(ForecastORM.subject_type == subject_type, ForecastORM.subject_id == subject_id)
        .order_by(ForecastORM.generated_at.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()
