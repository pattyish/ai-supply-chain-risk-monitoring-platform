"""GET endpoints for suppliers (doc §5)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.models.supply_chain import (
    Component,
    PurchaseOrder,
    Shipment,
    Supplier,
    SupplierComponent,
    SupplierFacility,
)
from app.schemas.supply_chain import (
    AlternateSupplierInfo,
    ComponentSummary,
    PurchaseOrderSummary,
    ShipmentSummary,
    SupplierDetail,
    SupplierFacilitySummary,
    SupplierSummary,
)

router = APIRouter(prefix="/suppliers", tags=["suppliers"], dependencies=[Depends(require_token)])


@router.get("", response_model=list[SupplierSummary])
async def list_suppliers(session: AsyncSession = Depends(get_session)) -> list[SupplierSummary]:
    rows = (await session.execute(select(Supplier).order_by(Supplier.name))).scalars().all()
    return [SupplierSummary.model_validate(row) for row in rows]


@router.get("/{supplier_id}", response_model=SupplierDetail)
async def get_supplier(supplier_id: int, session: AsyncSession = Depends(get_session)) -> SupplierDetail:
    supplier = await session.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="supplier not found")

    facilities = (
        await session.execute(select(SupplierFacility).where(SupplierFacility.supplier_id == supplier_id))
    ).scalars().all()

    components = (
        await session.execute(
            select(Component)
            .join(SupplierComponent, SupplierComponent.component_id == Component.id)
            .where(SupplierComponent.supplier_id == supplier_id)
        )
    ).scalars().all()

    open_pos = (
        await session.execute(
            select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id, PurchaseOrder.status == "open")
        )
    ).scalars().all()

    active_shipments = (
        await session.execute(
            select(Shipment).where(Shipment.supplier_id == supplier_id, Shipment.actual_arrival.is_(None))
        )
    ).scalars().all()

    alt_stmt = (
        select(SupplierComponent)
        .join(Component, SupplierComponent.component_id == Component.id)
        .where(SupplierComponent.is_alternate.is_(True), Component.primary_supplier_id == supplier_id)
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

    return SupplierDetail(
        **SupplierSummary.model_validate(supplier).model_dump(),
        facilities=[SupplierFacilitySummary.model_validate(f) for f in facilities],
        components_supplied=[ComponentSummary.model_validate(c) for c in components],
        open_purchase_orders=[PurchaseOrderSummary.model_validate(po) for po in open_pos],
        active_shipments=[ShipmentSummary.model_validate(s) for s in active_shipments],
        alternate_suppliers=alt_infos,
    )
