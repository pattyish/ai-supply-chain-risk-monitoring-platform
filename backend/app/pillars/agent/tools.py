"""The agent's tools: plain functions over the unified event store, the
connected supply-chain data model, and Risk Cases, exposed to the Anthropic
tool-use loop. Keeping these as thin, typed functions (not agent-framework-
specific classes) makes them independently unit-testable - see
tests/test_agent_tools.py.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.event_schema import EntityType, RiskEvent, Severity
from app.core.impact import compute_component_impact
from app.core.risk_score import compute_risk_metrics
from app.models.cases import OPEN_CASE_STATUSES, Recommendation, RiskCase
from app.models.events import RiskEventORM
from app.models.supply_chain import Component, PurchaseOrder, Shipment, Supplier, SupplierComponent
from app.pillars.forecasting.model import build_models
from app.pillars.forecasting.synthetic_data import load_or_generate_dataset
from app.seed.demo_entities import SKUS, get_sku

TOOL_DEFINITIONS = [
    {
        "name": "query_recent_events",
        "description": (
            "Query recent risk events from the unified event store, optionally filtered by "
            "entity type, entity id, or minimum severity. Use this to find out what has "
            "actually been observed/reported about a facility, supplier, shipment, component, "
            "or lane before answering."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "entity_type": {
                    "type": "string",
                    "enum": ["facility", "supplier", "shipment", "sku", "lane"],
                    "description": "Filter to this entity type. Omit to search across all types.",
                },
                "entity_id": {
                    "type": "string",
                    "description": "Filter to this exact entity id, e.g. 'SKU-4471'.",
                },
                "severity": {
                    "type": "string",
                    "enum": ["info", "warning", "critical"],
                    "description": "Only return events at exactly this severity.",
                },
                "limit": {"type": "integer", "description": "Max events to return (default 10)."},
            },
        },
    },
    {
        "name": "get_forecast",
        "description": (
            "Get the current demand/delay forecast for a specific component (by SKU), including "
            "the forecast delay in days, an 80% confidence interval, and whether it crosses "
            "the warning/critical risk threshold."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sku_id": {"type": "string", "description": "e.g. 'SKU-4471'"},
            },
            "required": ["sku_id"],
        },
    },
    {
        "name": "get_alternative_suppliers",
        "description": (
            "Get pre-vetted alternate suppliers on file for a given component (by SKU), with "
            "lead time and relative cost - useful when recommending a mitigation for a "
            "supplier-driven risk."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "component_sku": {"type": "string", "description": "e.g. 'SKU-4471'"},
            },
            "required": ["component_sku"],
        },
    },
    {
        "name": "get_risk_score",
        "description": (
            "Get the current unified risk score (0-100) and supporting counts (active alerts, "
            "facilities monitored, shipments at risk) across the whole platform."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_component_impact",
        "description": (
            "Get the calculated business impact for a component (by SKU): available inventory, "
            "incoming quantity and predicted arrival, projected runout date, shortage quantity, "
            "affected production orders, finished units at risk, and financial exposure. This is "
            "a real calculation over the connected data model, not a forecast or an opinion."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"sku": {"type": "string", "description": "e.g. 'SKU-4471'"}},
            "required": ["sku"],
        },
    },
    {
        "name": "get_supplier_profile",
        "description": (
            "Get a supplier's profile: risk level, criticality, single-source status, "
            "facilities, components supplied, and counts of open purchase orders and active "
            "shipments."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"supplier_code": {"type": "string", "description": "e.g. 'SUP-NORTHBRIDGE'"}},
            "required": ["supplier_code"],
        },
    },
    {
        "name": "list_open_cases",
        "description": (
            "List the highest-priority open Risk Cases across the platform, ordered by "
            "priority score (most urgent first). Use this to answer 'what are the highest "
            "risks today' style questions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "description": "Max cases to return (default 10)."}},
        },
    },
    {
        "name": "get_case",
        "description": (
            "Get full detail for one Risk Case by its case number (e.g. 'CASE-0001'): title, "
            "severity, status, owner, financial exposure, and how many affected records/"
            "recommendations it has."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"case_number": {"type": "string", "description": "e.g. 'CASE-0001'"}},
            "required": ["case_number"],
        },
    },
    {
        "name": "get_recommendations",
        "description": "Get the generated response-option recommendations for a Risk Case, with cost/benefit/risk for each.",
        "input_schema": {
            "type": "object",
            "properties": {"case_number": {"type": "string", "description": "e.g. 'CASE-0001'"}},
            "required": ["case_number"],
        },
    },
]


async def query_recent_events(
    session: AsyncSession,
    entity_type: EntityType | None = None,
    entity_id: str | None = None,
    severity: Severity | None = None,
    limit: int = 10,
) -> list[dict]:
    stmt = select(RiskEventORM).order_by(RiskEventORM.created_at.desc()).limit(min(limit, 50))
    if entity_type:
        stmt = stmt.where(RiskEventORM.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(RiskEventORM.entity_id == entity_id)
    if severity:
        stmt = stmt.where(RiskEventORM.severity == severity)

    result = await session.execute(stmt)
    events = [RiskEvent.model_validate(row, from_attributes=True) for row in result.scalars().all()]
    return [
        {
            "id": e.id,
            "source_pillar": e.source_pillar,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "entity_name": e.entity_name,
            "severity": e.severity,
            "title": e.title,
            "description": e.description,
            "confidence": e.confidence,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]


async def get_forecast(sku_id: str) -> dict:
    sku = get_sku(sku_id)
    if sku is None:
        return {"error": f"unknown sku_id '{sku_id}'. Known SKUs: {[s['id'] for s in SKUS]}"}

    dataset = load_or_generate_dataset()
    if sku_id not in set(dataset["sku_id"]):
        return {"error": f"no forecasting data available for '{sku_id}'"}

    models = build_models(dataset[dataset["sku_id"] == sku_id])
    series = dataset[dataset["sku_id"] == sku_id].sort_values("day_index")["delay_days"].reset_index(drop=True)
    forecast = models[sku_id].forecast_next(series)
    forecast["sku_name"] = sku["name"]
    return forecast


async def get_alternative_suppliers(session: AsyncSession, component_sku: str) -> dict:
    component = (await session.execute(select(Component).where(Component.sku == component_sku))).scalar_one_or_none()
    if component is None:
        return {"error": f"unknown component sku '{component_sku}'"}

    alt_stmt = select(SupplierComponent).where(
        SupplierComponent.component_id == component.id, SupplierComponent.is_alternate.is_(True)
    )
    alternates = (await session.execute(alt_stmt)).scalars().all()
    alt_infos = []
    for alt in alternates:
        supplier = await session.get(Supplier, alt.supplier_id)
        if supplier is not None:
            alt_infos.append(
                {
                    "name": supplier.name,
                    "lead_time_days": alt.lead_time_days,
                    "relative_cost": alt.relative_cost,
                }
            )
    return {"component_sku": component_sku, "component_name": component.name, "alternatives": alt_infos}


async def get_risk_score(session: AsyncSession) -> dict:
    return await compute_risk_metrics(session)


async def get_component_impact_tool(session: AsyncSession, sku: str) -> dict:
    component = (await session.execute(select(Component).where(Component.sku == sku))).scalar_one_or_none()
    if component is None:
        return {"error": f"unknown component sku '{sku}'"}
    impact = await compute_component_impact(session, component.id)
    if impact is None:
        return {"error": f"could not compute impact for '{sku}'"}
    return {
        "sku": impact.sku,
        "name": impact.name,
        "quantity_on_hand": impact.quantity_on_hand,
        "quantity_available": impact.quantity_available,
        "safety_stock": impact.safety_stock,
        "incoming_qty": impact.incoming_qty,
        "predicted_arrival_date": impact.predicted_arrival_date.isoformat() if impact.predicted_arrival_date else None,
        "projected_runout_date": impact.projected_runout_date.isoformat() if impact.projected_runout_date else None,
        "shortage_quantity": impact.shortage_quantity,
        "finished_units_at_risk": impact.finished_units_at_risk,
        "financial_exposure": impact.financial_exposure,
        "affected_production_orders": [
            {"order_number": o.order_number, "finished_product": o.finished_product, "planned_qty": o.planned_qty}
            for o in impact.affected_production_orders
        ],
    }


async def get_supplier_profile(session: AsyncSession, supplier_code: str) -> dict:
    supplier = (await session.execute(select(Supplier).where(Supplier.code == supplier_code))).scalar_one_or_none()
    if supplier is None:
        return {"error": f"unknown supplier code '{supplier_code}'"}

    components = (
        await session.execute(
            select(Component)
            .join(SupplierComponent, SupplierComponent.component_id == Component.id)
            .where(SupplierComponent.supplier_id == supplier.id)
        )
    ).scalars().all()
    open_po_count = len(
        (
            await session.execute(
                select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier.id, PurchaseOrder.status == "open")
            )
        )
        .scalars()
        .all()
    )
    active_shipment_count = len(
        (
            await session.execute(
                select(Shipment).where(Shipment.supplier_id == supplier.id, Shipment.actual_arrival.is_(None))
            )
        )
        .scalars()
        .all()
    )
    return {
        "code": supplier.code,
        "name": supplier.name,
        "status": supplier.status,
        "country": supplier.country,
        "risk_level": supplier.risk_level,
        "criticality": supplier.criticality,
        "single_source": supplier.single_source,
        "components_supplied": [c.sku for c in components],
        "open_purchase_orders": open_po_count,
        "active_shipments": active_shipment_count,
    }


async def list_open_cases(session: AsyncSession, limit: int = 10) -> list[dict]:
    stmt = (
        select(RiskCase)
        .where(RiskCase.status.in_(OPEN_CASE_STATUSES))
        .order_by(RiskCase.priority_score.desc())
        .limit(min(limit, 25))
    )
    cases = (await session.execute(stmt)).scalars().all()
    return [
        {
            "case_number": c.case_number,
            "title": c.title,
            "severity": c.severity,
            "status": c.status,
            "priority_score": c.priority_score,
            "financial_exposure": c.financial_exposure,
            "due_date": c.due_date.isoformat() if c.due_date else None,
        }
        for c in cases
    ]


async def get_case(session: AsyncSession, case_number: str) -> dict:
    case = (await session.execute(select(RiskCase).where(RiskCase.case_number == case_number))).scalar_one_or_none()
    if case is None:
        return {"error": f"unknown case number '{case_number}'"}
    recommendation_count = len(
        (await session.execute(select(Recommendation).where(Recommendation.case_id == case.id))).scalars().all()
    )
    return {
        "case_number": case.case_number,
        "title": case.title,
        "summary": case.summary,
        "severity": case.severity,
        "status": case.status,
        "financial_exposure": case.financial_exposure,
        "confidence": case.confidence,
        "priority_score": case.priority_score,
        "due_date": case.due_date.isoformat() if case.due_date else None,
        "recommendation_count": recommendation_count,
    }


async def get_recommendations(session: AsyncSession, case_number: str) -> list[dict] | dict:
    case = (await session.execute(select(RiskCase).where(RiskCase.case_number == case_number))).scalar_one_or_none()
    if case is None:
        return {"error": f"unknown case number '{case_number}'"}
    rows = (await session.execute(select(Recommendation).where(Recommendation.case_id == case.id))).scalars().all()
    return [
        {
            "action_type": r.action_type,
            "reason": r.reason,
            "estimated_cost": r.estimated_cost,
            "estimated_benefit": r.estimated_benefit,
            "expected_delay_reduction_days": r.expected_delay_reduction_days,
            "risks": r.risks,
            "assumptions": r.assumptions,
            "confidence": r.confidence,
            "status": r.status,
        }
        for r in rows
    ]


async def dispatch_tool_call(session: AsyncSession, tool_name: str, tool_input: dict) -> dict | list:
    if tool_name == "query_recent_events":
        return await query_recent_events(
            session,
            entity_type=tool_input.get("entity_type"),
            entity_id=tool_input.get("entity_id"),
            severity=tool_input.get("severity"),
            limit=tool_input.get("limit", 10),
        )
    if tool_name == "get_forecast":
        return await get_forecast(tool_input["sku_id"])
    if tool_name == "get_alternative_suppliers":
        return await get_alternative_suppliers(session, tool_input["component_sku"])
    if tool_name == "get_risk_score":
        return await get_risk_score(session)
    if tool_name == "get_component_impact":
        return await get_component_impact_tool(session, tool_input["sku"])
    if tool_name == "get_supplier_profile":
        return await get_supplier_profile(session, tool_input["supplier_code"])
    if tool_name == "list_open_cases":
        return await list_open_cases(session, tool_input.get("limit", 10))
    if tool_name == "get_case":
        return await get_case(session, tool_input["case_number"])
    if tool_name == "get_recommendations":
        return await get_recommendations(session, tool_input["case_number"])
    return {"error": f"unknown tool '{tool_name}'"}
