"""GET endpoints for production orders (doc §10)."""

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
    InventoryItem,
    ProductionOrder,
    ProductionOrderComponent,
)
from app.schemas.supply_chain import (
    ProductionOrderComponentOut,
    ProductionOrderDetail,
    ProductionOrderSummary,
)

router = APIRouter(prefix="/production-orders", tags=["production"], dependencies=[Depends(require_token)])


async def _risk_status(session: AsyncSession, order_id: int) -> str:
    """An order is 'at_risk' if any of its required components has a
    projected runout date on/before this order's planned start date."""
    order = await session.get(ProductionOrder, order_id)
    if order is None:
        return "on_track"
    requirements = (
        await session.execute(
            select(ProductionOrderComponent).where(ProductionOrderComponent.production_order_id == order_id)
        )
    ).scalars().all()
    for req in requirements:
        impact = await compute_component_impact(session, req.component_id)
        if impact and impact.projected_runout_date and impact.projected_runout_date <= order.planned_start_date:
            return "at_risk"
    return "on_track"


async def _to_summary(session: AsyncSession, row: ProductionOrder) -> ProductionOrderSummary:
    summary = ProductionOrderSummary.model_validate(row)
    facility = await session.get(Facility, row.facility_id)
    summary.facility_name = facility.name if facility else None
    summary.risk_status = await _risk_status(session, row.id)
    return summary


@router.get("", response_model=list[ProductionOrderSummary])
async def list_production_orders(session: AsyncSession = Depends(get_session)) -> list[ProductionOrderSummary]:
    rows = (
        await session.execute(select(ProductionOrder).order_by(ProductionOrder.planned_start_date))
    ).scalars().all()
    return [await _to_summary(session, row) for row in rows]


@router.get("/{order_id}", response_model=ProductionOrderDetail)
async def get_production_order(order_id: int, session: AsyncSession = Depends(get_session)) -> ProductionOrderDetail:
    order = await session.get(ProductionOrder, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="production order not found")

    requirements = (
        await session.execute(
            select(ProductionOrderComponent).where(ProductionOrderComponent.production_order_id == order_id)
        )
    ).scalars().all()
    components_out = []
    for req in requirements:
        component = await session.get(Component, req.component_id)
        inventory_rows = (
            await session.execute(select(InventoryItem).where(InventoryItem.component_id == req.component_id))
        ).scalars().all()
        available = sum(r.quantity_on_hand - r.quantity_allocated for r in inventory_rows)
        components_out.append(
            ProductionOrderComponentOut(
                component_id=req.component_id,
                component_sku=component.sku if component else None,
                component_name=component.name if component else None,
                qty_required=req.qty_required,
                qty_available=available,
            )
        )

    summary = await _to_summary(session, order)
    return ProductionOrderDetail(**summary.model_dump(), components=components_out)
