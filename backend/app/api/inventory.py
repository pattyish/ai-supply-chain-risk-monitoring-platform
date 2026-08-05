"""GET endpoint for inventory (doc §9). Runout/shortage is computed live via
`app/core/impact.py` rather than trusting `InventoryItem.incoming_qty` alone,
since the doc calls for predicted (not just planned) arrival dates."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_token
from app.core.db import get_session
from app.core.impact import compute_component_impact
from app.models.supply_chain import Component, Facility, InventoryItem
from app.schemas.supply_chain import InventoryItemOut

router = APIRouter(prefix="/inventory", tags=["inventory"], dependencies=[Depends(require_token)])


@router.get("", response_model=list[InventoryItemOut])
async def list_inventory(session: AsyncSession = Depends(get_session)) -> list[InventoryItemOut]:
    rows = (await session.execute(select(InventoryItem))).scalars().all()
    out: list[InventoryItemOut] = []
    for row in rows:
        component = await session.get(Component, row.component_id)
        facility = await session.get(Facility, row.facility_id)
        item = InventoryItemOut.model_validate(row)
        item.component_sku = component.sku if component else None
        item.component_name = component.name if component else None
        item.facility_name = facility.name if facility else None
        item.quantity_available = row.quantity_on_hand - row.quantity_allocated
        impact = await compute_component_impact(session, row.component_id)
        item.projected_runout_date = impact.projected_runout_date if impact else None
        out.append(item)
    return out
