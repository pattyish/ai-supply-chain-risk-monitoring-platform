from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.core.entity_resolution import MATCHED, NEEDS_CONFIRMATION, UNMATCHED, resolve_entity
from app.models.supply_chain import Component, Facility, Shipment, Supplier


@pytest.mark.asyncio
async def test_exact_code_match_is_matched(db_session):
    db_session.add(Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components"))
    await db_session.commit()

    result = await resolve_entity(db_session, "supplier", "SUP-NORTHBRIDGE", "Northbridge Components")

    assert result.status == MATCHED
    assert result.table == "supplier"
    assert result.record_id is not None


@pytest.mark.asyncio
async def test_component_matches_by_sku(db_session):
    db_session.add(Component(sku="SKU-4471", name="Control Module"))
    await db_session.commit()

    result = await resolve_entity(db_session, "sku", "SKU-4471", "Control Module")

    assert result.status == MATCHED
    assert result.table == "component"


@pytest.mark.asyncio
async def test_facility_matches_by_code(db_session):
    db_session.add(Facility(code="FAC-DAL", name="Dallas Assembly Plant"))
    await db_session.commit()

    result = await resolve_entity(db_session, "facility", "FAC-DAL", "Dallas Assembly Plant")

    assert result.status == MATCHED


@pytest.mark.asyncio
async def test_shipment_matches_by_number(db_session):
    supplier = Supplier(code="SUP-X", name="X Corp")
    db_session.add(supplier)
    await db_session.flush()
    db_session.add(
        Shipment(
            shipment_number="CN-24810", supplier_id=supplier.id,
            expected_arrival=date(2026, 8, 1), predicted_arrival=date(2026, 8, 5),
            last_update_time=datetime(2026, 7, 1, tzinfo=UTC),
        )
    )
    await db_session.commit()

    result = await resolve_entity(db_session, "shipment", "CN-24810", "Shipment CN-24810")

    assert result.status == MATCHED


@pytest.mark.asyncio
async def test_unknown_entity_id_is_unmatched(db_session):
    db_session.add(Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components"))
    await db_session.commit()

    result = await resolve_entity(db_session, "supplier", "SUP-DOES-NOT-EXIST", "Some Made Up Supplier")

    assert result.status == UNMATCHED
    assert result.table is None


@pytest.mark.asyncio
async def test_lane_entity_type_is_always_unmatched(db_session):
    result = await resolve_entity(db_session, "lane", "LANE-MX-DAL", "Monterrey, MX -> Dallas, US")
    assert result.status == UNMATCHED


@pytest.mark.asyncio
async def test_fuzzy_name_match_needs_confirmation(db_session):
    db_session.add(Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components"))
    await db_session.commit()

    # Wrong id, but the entity_name is a substring match against the real supplier's name.
    result = await resolve_entity(db_session, "supplier", "SUP-TYPO-ID", "Northbridge")

    assert result.status == NEEDS_CONFIRMATION
