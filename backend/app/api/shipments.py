"""GET endpoints for shipments (doc §8)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.models.supply_chain import Component, PurchaseOrder, Shipment, ShipmentLine, Supplier
from app.schemas.supply_chain import (
    PurchaseOrderSummary,
    ShipmentDetail,
    ShipmentLineOut,
    ShipmentSummary,
)

router = APIRouter(prefix="/shipments", tags=["shipments"], dependencies=[Depends(require_token)])


async def _to_summary(session: AsyncSession, row: Shipment) -> ShipmentSummary:
    summary = ShipmentSummary.model_validate(row)
    supplier = await session.get(Supplier, row.supplier_id)
    summary.supplier_name = supplier.name if supplier else None
    return summary


@router.get("", response_model=list[ShipmentSummary])
async def list_shipments(session: AsyncSession = Depends(get_session)) -> list[ShipmentSummary]:
    rows = (
        await session.execute(select(Shipment).order_by(Shipment.predicted_arrival))
    ).scalars().all()
    return [await _to_summary(session, row) for row in rows]


@router.get("/{shipment_id}", response_model=ShipmentDetail)
async def get_shipment(shipment_id: int, session: AsyncSession = Depends(get_session)) -> ShipmentDetail:
    shipment = await session.get(Shipment, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=404, detail="shipment not found")

    lines = (
        await session.execute(select(ShipmentLine).where(ShipmentLine.shipment_id == shipment_id))
    ).scalars().all()
    line_outs = []
    for line in lines:
        out = ShipmentLineOut.model_validate(line)
        component = await session.get(Component, line.component_id)
        out.component_sku = component.sku if component else None
        line_outs.append(out)

    po = await session.get(PurchaseOrder, shipment.po_id) if shipment.po_id else None

    summary = await _to_summary(session, shipment)
    return ShipmentDetail(
        **summary.model_dump(),
        lines=line_outs,
        po=PurchaseOrderSummary.model_validate(po) if po else None,
    )
