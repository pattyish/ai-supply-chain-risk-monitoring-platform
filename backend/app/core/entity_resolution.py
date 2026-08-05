"""Resolves an incoming RiskEvent's loose `(entity_type, entity_id/entity_name)`
string pair against real supply-chain records (doc §11: "attempt to match an
event to existing suppliers, facilities, components, shipments... uncertain
matches should require human confirmation").

Previously, `entity_id` was only ever matched by convention against static
dicts in `app/seed/demo_entities.py` - there was no referential integrity and
no way to tell a confident match from a guess. This module is the first real
link between pillar output and the connected data model, and its result
(`match_status`) is what `case_manager.py` uses to decide whether an event is
even eligible to open/attach to a Risk Case.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.events import RiskEventORM
from app.models.supply_chain import Component, Facility, Shipment, Supplier

MATCHED = "matched"
NEEDS_CONFIRMATION = "needs_confirmation"
UNMATCHED = "unmatched"

# Maps a RiskEvent.entity_type to the table it should be resolved against and
# the column that carries the human-readable code/sku/number convention.
_LOOKUP_BY_ENTITY_TYPE: dict[str, tuple[type, str, str]] = {
    "supplier": (Supplier, "supplier", "code"),
    "sku": (Component, "component", "sku"),
    "component": (Component, "component", "sku"),
    "facility": (Facility, "facility", "code"),
    "shipment": (Shipment, "shipment", "shipment_number"),
}


@dataclass
class MatchResult:
    table: str | None
    record_id: int | None
    status: str


async def resolve_entity(session: AsyncSession, entity_type: str, entity_id: str, entity_name: str) -> MatchResult:
    lookup = _LOOKUP_BY_ENTITY_TYPE.get(entity_type)
    if lookup is None:
        # e.g. "lane" - no real table backs it in this pass, so it's always unmatched.
        return MatchResult(table=None, record_id=None, status=UNMATCHED)

    model, table_name, code_column = lookup
    column = getattr(model, code_column)

    exact = (await session.execute(select(model).where(column == entity_id))).scalar_one_or_none()
    if exact is not None:
        return MatchResult(table=table_name, record_id=exact.id, status=MATCHED)

    name_column = getattr(model, "name", None)
    if name_column is not None and entity_name:
        fuzzy: list[Any] = list(
            (await session.execute(select(model).where(name_column.ilike(f"%{entity_name}%")))).scalars().all()
        )
        if len(fuzzy) == 1:
            return MatchResult(table=table_name, record_id=fuzzy[0].id, status=NEEDS_CONFIRMATION)

    return MatchResult(table=None, record_id=None, status=UNMATCHED)


async def resolve_and_annotate(session: AsyncSession, event_row: RiskEventORM) -> MatchResult:
    """Resolves the event and writes the result directly onto the ORM row
    (caller is responsible for committing)."""
    result = await resolve_entity(session, event_row.entity_type, event_row.entity_id, event_row.entity_name)
    event_row.matched_entity_table = result.table
    event_row.matched_entity_id = result.record_id
    event_row.match_status = result.status
    return result
