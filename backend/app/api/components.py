"""GET endpoints for components (doc §6)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.core.impact import compute_component_impact
from app.models.supply_chain import (
    Component,
    Facility,
    ProductionOrder,
    ProductionOrderComponent,
    PurchaseOrder,
    PurchaseOrderLine,
    Shipment,
    ShipmentLine,
    Supplier,
    SupplierComponent,
)
from app.schemas.supply_chain import (
    AlternateSupplierInfo,
    ComponentDetail,
    ComponentImpactOut,
    ComponentSummary,
    InventoryItemOut,
    ProductionOrderSummary,
    PurchaseOrderSummary,
    ShipmentSummary,
)

router = APIRouter(prefix="/components", tags=["components"], dependencies=[Depends(require_token)])


async def _to_summary(session: AsyncSession, row: Component) -> ComponentSummary:
    summary = ComponentSummary.model_validate(row)
    if row.primary_supplier_id:
        supplier = await session.get(Supplier, row.primary_supplier_id)
        summary.primary_supplier_name = supplier.name if supplier else None
    return summary


@router.get("", response_model=list[ComponentSummary])
async def list_components(session: AsyncSession = Depends(get_session)) -> list[ComponentSummary]:
    rows = (await session.execute(select(Component).order_by(Component.sku))).scalars().all()
    return [await _to_summary(session, row) for row in rows]


@router.get("/{component_id}", response_model=ComponentDetail)
async def get_component(component_id: int, session: AsyncSession = Depends(get_session)) -> ComponentDetail:
    component = await session.get(Component, component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="component not found")

    from app.models.supply_chain import InventoryItem

    inventory_rows = (
        await session.execute(select(InventoryItem).where(InventoryItem.component_id == component_id))
    ).scalars().all()
    inventory_out = []
    for inv in inventory_rows:
        facility = await session.get(Facility, inv.facility_id)
        out = InventoryItemOut.model_validate(inv)
        out.component_sku = component.sku
        out.component_name = component.name
        out.facility_name = facility.name if facility else None
        out.quantity_available = inv.quantity_on_hand - inv.quantity_allocated
        inventory_out.append(out)

    open_pos = (
        await session.execute(
            select(PurchaseOrder)
            .join(PurchaseOrderLine, PurchaseOrderLine.po_id == PurchaseOrder.id)
            .where(PurchaseOrderLine.component_id == component_id, PurchaseOrder.status == "open")
        )
    ).scalars().all()

    active_shipments = (
        await session.execute(
            select(Shipment)
            .join(ShipmentLine, ShipmentLine.shipment_id == Shipment.id)
            .where(ShipmentLine.component_id == component_id, Shipment.actual_arrival.is_(None))
        )
    ).scalars().all()

    production_orders = (
        await session.execute(
            select(ProductionOrder)
            .join(ProductionOrderComponent, ProductionOrderComponent.production_order_id == ProductionOrder.id)
            .where(ProductionOrderComponent.component_id == component_id)
        )
    ).scalars().all()

    alt_stmt = select(SupplierComponent).where(
        SupplierComponent.component_id == component_id, SupplierComponent.is_alternate.is_(True)
    )
    alternates = (await session.execute(alt_stmt)).scalars().all()
    alt_infos = []
    for alt in alternates:
        alt_supplier = await session.get(Supplier, alt.supplier_id)
        if alt_supplier is not None:
            alt_infos.append(
                AlternateSupplierInfo(
                    name=alt_supplier.name, lead_time_days=alt.lead_time_days, relative_cost=alt.relative_cost
                )
            )

    impact = await compute_component_impact(session, component_id)
    impact_out = (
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
        if impact
        else None
    )

    summary = await _to_summary(session, component)
    return ComponentDetail(
        **summary.model_dump(),
        alternate_suppliers=alt_infos,
        inventory=inventory_out,
        open_purchase_orders=[PurchaseOrderSummary.model_validate(po) for po in open_pos],
        active_shipments=[ShipmentSummary.model_validate(s) for s in active_shipments],
        related_production_orders=[ProductionOrderSummary.model_validate(p) for p in production_orders],
        impact=impact_out,
    )
