from __future__ import annotations

import pytest

from app.models.supply_chain import Component, Supplier, SupplierComponent
from app.pillars.agent.tools import (
    dispatch_tool_call,
    get_alternative_suppliers,
    get_risk_score,
    query_recent_events,
)


@pytest.mark.asyncio
async def test_query_recent_events_filters_by_entity_id(db_session, make_event_row):
    db_session.add_all(
        [
            make_event_row(entity_id="SKU-4471", title="Delay risk elevated"),
            make_event_row(entity_id="SKU-2210", title="Unrelated SKU event"),
        ]
    )
    await db_session.commit()

    results = await query_recent_events(db_session, entity_id="SKU-4471")

    assert len(results) == 1
    assert results[0]["entity_id"] == "SKU-4471"
    assert results[0]["title"] == "Delay risk elevated"


@pytest.mark.asyncio
async def test_query_recent_events_filters_by_severity(db_session, make_event_row):
    db_session.add_all(
        [
            make_event_row(severity="critical", title="Critical one"),
            make_event_row(severity="info", title="Info one"),
        ]
    )
    await db_session.commit()

    results = await query_recent_events(db_session, severity="critical")

    assert len(results) == 1
    assert results[0]["severity"] == "critical"


@pytest.mark.asyncio
async def test_get_risk_score_reflects_seeded_events(db_session, make_event_row):
    db_session.add_all(
        [
            make_event_row(severity="critical", entity_type="sku", entity_id="SKU-4471"),
            make_event_row(severity="warning", entity_type="facility", entity_id="FAC-LAX"),
        ]
    )
    await db_session.commit()

    metrics = await get_risk_score(db_session)

    assert metrics["total_events"] == 2
    assert metrics["critical_alerts"] == 1
    assert metrics["risk_score"] > 0


@pytest.mark.asyncio
async def test_get_alternative_suppliers_known_component(db_session):
    primary = Supplier(code="SUP-NORTHBRIDGE", name="Northbridge Components", single_source=True)
    alternate = Supplier(code="SUP-MERIDIAN", name="Meridian Precision Manufacturing")
    db_session.add_all([primary, alternate])
    await db_session.flush()

    component = Component(sku="SKU-4471", name="Control Module", primary_supplier_id=primary.id)
    db_session.add(component)
    await db_session.flush()

    db_session.add(
        SupplierComponent(
            supplier_id=alternate.id, component_id=component.id,
            is_alternate=True, lead_time_days=11, relative_cost="+15%",
        )
    )
    await db_session.commit()

    result = await get_alternative_suppliers(db_session, "SKU-4471")
    assert result["component_sku"] == "SKU-4471"
    assert len(result["alternatives"]) == 1
    assert result["alternatives"][0]["name"] == "Meridian Precision Manufacturing"


@pytest.mark.asyncio
async def test_get_alternative_suppliers_unknown_component_returns_error(db_session):
    result = await get_alternative_suppliers(db_session, "SKU-DOES-NOT-EXIST")
    assert "error" in result


@pytest.mark.asyncio
async def test_dispatch_tool_call_routes_to_correct_tool(db_session, make_event_row):
    db_session.add(make_event_row(entity_id="SKU-4471"))
    await db_session.commit()

    result = await dispatch_tool_call(
        db_session, "query_recent_events", {"entity_id": "SKU-4471"}
    )
    assert isinstance(result, list)
    assert result[0]["entity_id"] == "SKU-4471"


@pytest.mark.asyncio
async def test_dispatch_tool_call_unknown_tool_returns_error(db_session):
    result = await dispatch_tool_call(db_session, "not_a_real_tool", {})
    assert "error" in result
