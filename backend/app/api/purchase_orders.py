"""GET endpoints for purchase orders (doc §7)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.models.supply_chain import Component, PurchaseOrder, PurchaseOrderLine, Shipment, Supplier
from app.schemas.supply_chain import (
    PurchaseOrderDetail,
    PurchaseOrderLineOut,
    PurchaseOrderSummary,
    ShipmentSummary,
)

router = APIRouter(prefix="/purchase-orders", tags=["purchase_orders"], dependencies=[Depends(require_token)])


async def _to_summary(session: AsyncSession, row: PurchaseOrder) -> PurchaseOrderSummary:
    summary = PurchaseOrderSummary.model_validate(row)
    supplier = await session.get(Supplier, row.supplier_id)
    summary.supplier_name = supplier.name if supplier else None
    return summary


@router.get("", response_model=list[PurchaseOrderSummary])
async def list_purchase_orders(session: AsyncSession = Depends(get_session)) -> list[PurchaseOrderSummary]:
    rows = (await session.execute(select(PurchaseOrder).order_by(PurchaseOrder.order_date.desc()))).scalars().all()
    return [await _to_summary(session, row) for row in rows]


@router.get("/{po_id}", response_model=PurchaseOrderDetail)
async def get_purchase_order(po_id: int, session: AsyncSession = Depends(get_session)) -> PurchaseOrderDetail:
    po = await session.get(PurchaseOrder, po_id)
    if po is None:
        raise HTTPException(status_code=404, detail="purchase order not found")

    lines = (await session.execute(select(PurchaseOrderLine).where(PurchaseOrderLine.po_id == po_id))).scalars().all()
    line_outs = []
    for line in lines:
        out = PurchaseOrderLineOut.model_validate(line)
        component = await session.get(Component, line.component_id)
        out.component_sku = component.sku if component else None
        out.outstanding_qty = line.ordered_qty - line.received_qty
        line_outs.append(out)

    shipments = (await session.execute(select(Shipment).where(Shipment.po_id == po_id))).scalars().all()
    shipment_outs = []
    for shipment in shipments:
        s_out = ShipmentSummary.model_validate(shipment)
        supplier = await session.get(Supplier, shipment.supplier_id)
        s_out.supplier_name = supplier.name if supplier else None
        shipment_outs.append(s_out)

    summary = await _to_summary(session, po)
    return PurchaseOrderDetail(**summary.model_dump(), lines=line_outs, shipments=shipment_outs)
