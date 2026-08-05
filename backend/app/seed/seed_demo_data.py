"""Populates the full connected data model on first run: users, suppliers,
components, purchase orders, shipments, inventory, and production orders
(doc §32's demo scenario - Northbridge Components / Monterrey Plant 2 /
SKU-4471 / PO-8831 / Shipment CN-24810 / Dallas Assembly Plant / production
orders PROD-1934 & PROD-1941 - plus supporting "noise" records), then a
history of risk events telling that scenario's story across pillars.

A second, smaller scenario (Kaiyuan Precision Fasteners / SKU-9042 / PO-7742 /
Shipment SHP-33190 / Chicago Fulfillment Center / PROD-6610) exists purely to
give the what-if simulator a second, distinct example to demo against: its
shipment is exactly 9 days later than its first shortage date, so "Expedite
Full Shipment" cleanly zeroes out the shortage - deliberately different
numbers from the Northbridge scenario so the two don't look identical.

Each seeded event is run through the exact same `entity_resolution` +
`case_manager` pipeline `event_bus` uses for live events, so a real Risk Case
already exists (with recommendations, impact, and a timeline) the first time
the app starts - not just once the background pillars happen to re-detect it.

Idempotent: skips if `suppliers` already has rows. Use `--reset` to wipe and
reseed (handy between demo runs).
"""

from __future__ import annotations

import asyncio
import logging
import random
import sys
import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select

from app.core.auth import hash_password
from app.core.case_manager import handle_resolved_event
from app.core.db import async_session_factory
from app.core.entity_resolution import resolve_and_annotate
from app.core.migrations import run_migrations
from app.models.cases import (
    Recommendation,
    RiskCase,
    RiskCaseAffectedRecord,
    RiskCaseEvent,
    RiskCaseTimelineEntry,
)
from app.models.events import RiskEventORM
from app.models.forecasts import ForecastORM
from app.models.supply_chain import (
    Component,
    Facility,
    InventoryItem,
    ProductionOrder,
    ProductionOrderComponent,
    PurchaseOrder,
    PurchaseOrderLine,
    Shipment,
    ShipmentLine,
    Supplier,
    SupplierComponent,
    SupplierFacility,
)
from app.models.users import (
    ROLE_ADMINISTRATOR,
    ROLE_COMPLIANCE_ANALYST,
    ROLE_EXECUTIVE,
    ROLE_PROCUREMENT_MANAGER,
    ROLE_PRODUCTION_PLANNER,
    ROLE_SUPPLY_CHAIN_MANAGER,
    User,
)

logger = logging.getLogger("supplyguard.seed")

_RNG_SEED = 20240115


def _today() -> date:
    return datetime.now(UTC).date()


def _day(offset: int) -> date:
    return _today() + timedelta(days=offset)


def _now_minus(days: float = 0, hours: float = 0) -> datetime:
    return datetime.now(UTC) - timedelta(days=days, hours=hours)


DEMO_USERS = [
    ("Sarah Chen", "sarah.chen@supplyguard.io", ROLE_SUPPLY_CHAIN_MANAGER),
    ("Alex Rivera", "alex.rivera@supplyguard.io", ROLE_PROCUREMENT_MANAGER),
    ("Priya Nair", "priya.nair@supplyguard.io", ROLE_PRODUCTION_PLANNER),
    ("Jordan Lee", "jordan.lee@supplyguard.io", ROLE_COMPLIANCE_ANALYST),
    ("Morgan Blake", "morgan.blake@supplyguard.io", ROLE_ADMINISTRATOR),
    ("Jamie Fox", "jamie.fox@supplyguard.io", ROLE_EXECUTIVE),
]


async def _seed_users(session) -> None:
    from app.config import get_settings

    password_hash = hash_password(get_settings().demo_password)
    for name, email, role in DEMO_USERS:
        session.add(User(name=name, email=email, password_hash=password_hash, role=role, created_at=datetime.now(UTC)))
    await session.flush()


async def _seed_master_data(session) -> dict:
    """Inserts every supplier/component/PO/shipment/inventory/production
    record for the demo scenario + surrounding noise. Returns a lookup dict
    of the key rows the event-narrative builder needs by code/sku/number."""
    facilities = {
        "FAC-LAX": Facility(code="FAC-LAX", name="Los Angeles Distribution Center", country="United States"),
        "FAC-DAL": Facility(code="FAC-DAL", name="Dallas Assembly Plant", country="United States"),
        "FAC-ATL": Facility(code="FAC-ATL", name="Atlanta Regional DC", country="United States"),
        "FAC-CHI": Facility(code="FAC-CHI", name="Chicago Fulfillment Center", country="United States"),
    }
    session.add_all(facilities.values())

    suppliers = {
        "SUP-NORTHBRIDGE": Supplier(
            code="SUP-NORTHBRIDGE", name="Northbridge Components", country="Mexico",
            status="active", risk_level="high", criticality="critical", single_source=True,
        ),
        "SUP-NORTHWIND": Supplier(
            code="SUP-NORTHWIND", name="Northwind Electronics", country="Taiwan",
            status="active", risk_level="low", criticality="standard", single_source=False,
        ),
        "SUP-ACME": Supplier(
            code="SUP-ACME", name="Acme Components", country="United States",
            status="active", risk_level="low", criticality="standard", single_source=False,
        ),
        "SUP-PACRIM": Supplier(
            code="SUP-PACRIM", name="PacRim Textiles", country="Vietnam",
            status="active", risk_level="medium", criticality="standard", single_source=False,
        ),
        "SUP-MERIDIAN": Supplier(
            code="SUP-MERIDIAN", name="Meridian Precision Manufacturing", country="Mexico",
            status="active", risk_level="low", criticality="standard", single_source=False,
        ),
        "SUP-FUJIWA": Supplier(
            code="SUP-FUJIWA", name="Fujiwa Industrial Co.", country="Taiwan",
            status="active", risk_level="low", criticality="standard", single_source=False,
        ),
        "SUP-KAIYUAN": Supplier(
            code="SUP-KAIYUAN", name="Kaiyuan Precision Fasteners", country="China",
            status="active", risk_level="high", criticality="critical", single_source=True,
        ),
        "SUP-DRAGONFLY": Supplier(
            code="SUP-DRAGONFLY", name="Dragonfly Manufacturing", country="Malaysia",
            status="active", risk_level="low", criticality="standard", single_source=False,
        ),
    }
    session.add_all(suppliers.values())
    await session.flush()

    session.add(
        SupplierFacility(
            supplier_id=suppliers["SUP-NORTHBRIDGE"].id, name="Monterrey Plant 2",
            country="Mexico", location="Monterrey, Nuevo Leon, Mexico",
        )
    )

    components = {
        "SKU-4471": Component(
            sku="SKU-4471", name="Control Module", criticality="critical",
            primary_supplier_id=suppliers["SUP-NORTHBRIDGE"].id, safety_stock=200, unit_value=850.0,
        ),
        "SKU-2210": Component(
            sku="SKU-2210", name="Precision Bearing Assembly", criticality="standard",
            primary_supplier_id=suppliers["SUP-ACME"].id, safety_stock=500, unit_value=42.0,
        ),
        "SKU-7788": Component(
            sku="SKU-7788", name="Woven Textile Roll - Grade B", criticality="standard",
            primary_supplier_id=suppliers["SUP-PACRIM"].id, safety_stock=300, unit_value=18.0,
        ),
        "SKU-9042": Component(
            sku="SKU-9042", name="Precision Weld Bracket", criticality="critical",
            primary_supplier_id=suppliers["SUP-KAIYUAN"].id, safety_stock=250, unit_value=65.0,
        ),
    }
    session.add_all(components.values())
    await session.flush()

    session.add_all(
        [
            SupplierComponent(
                supplier_id=suppliers["SUP-NORTHBRIDGE"].id, component_id=components["SKU-4471"].id, is_primary=True
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-MERIDIAN"].id, component_id=components["SKU-4471"].id,
                is_alternate=True, lead_time_days=11, relative_cost="+15%",
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-FUJIWA"].id, component_id=components["SKU-4471"].id,
                is_alternate=True, lead_time_days=18, relative_cost="+8%",
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-ACME"].id, component_id=components["SKU-2210"].id, is_primary=True
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-PACRIM"].id, component_id=components["SKU-7788"].id, is_primary=True
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-KAIYUAN"].id, component_id=components["SKU-9042"].id, is_primary=True
            ),
            SupplierComponent(
                supplier_id=suppliers["SUP-DRAGONFLY"].id, component_id=components["SKU-9042"].id,
                is_alternate=True, lead_time_days=14, relative_cost="+12%",
            ),
        ]
    )

    po_northbridge = PurchaseOrder(
        po_number="PO-8831", supplier_id=suppliers["SUP-NORTHBRIDGE"].id,
        order_date=_day(-45), required_date=_day(10), expected_delivery_date=_day(11), status="open",
    )
    po_acme = PurchaseOrder(
        po_number="PO-6120", supplier_id=suppliers["SUP-ACME"].id,
        order_date=_day(-20), required_date=_day(5), expected_delivery_date=_day(5), status="open",
    )
    po_pacrim = PurchaseOrder(
        po_number="PO-6455", supplier_id=suppliers["SUP-PACRIM"].id,
        order_date=_day(-30), required_date=_day(2), expected_delivery_date=_day(3), status="open",
    )
    po_kaiyuan = PurchaseOrder(
        po_number="PO-7742", supplier_id=suppliers["SUP-KAIYUAN"].id,
        order_date=_day(-40), required_date=_day(5), expected_delivery_date=_day(6), status="open",
    )
    session.add_all([po_northbridge, po_acme, po_pacrim, po_kaiyuan])
    await session.flush()

    session.add_all(
        [
            PurchaseOrderLine(po_id=po_northbridge.id, component_id=components["SKU-4471"].id, ordered_qty=4000, received_qty=0),
            PurchaseOrderLine(po_id=po_acme.id, component_id=components["SKU-2210"].id, ordered_qty=12000, received_qty=8000),
            PurchaseOrderLine(po_id=po_pacrim.id, component_id=components["SKU-7788"].id, ordered_qty=8500, received_qty=2000),
            PurchaseOrderLine(po_id=po_kaiyuan.id, component_id=components["SKU-9042"].id, ordered_qty=2500, received_qty=0),
        ]
    )

    shipment_northbridge = Shipment(
        shipment_number="CN-24810", po_id=po_northbridge.id, supplier_id=suppliers["SUP-NORTHBRIDGE"].id,
        carrier="DHL Global Forwarding", transport_mode="ocean", origin="Monterrey, MX", destination="Dallas, US",
        departure_date=_day(-11), expected_arrival=_day(11), predicted_arrival=_day(21), actual_arrival=None,
        current_milestone="In transit - customs clearance delay at Nuevo Laredo", last_update_time=datetime.now(UTC),
        delay_probability=0.76, predicted_delay_days_min=7.0, predicted_delay_days_max=10.0,
    )
    shipment_acme = Shipment(
        shipment_number="SHP-10298", po_id=po_acme.id, supplier_id=suppliers["SUP-ACME"].id,
        carrier="Werner Enterprises", transport_mode="truck", origin="Monterrey, MX", destination="Dallas, US",
        departure_date=_day(-2), expected_arrival=_day(5), predicted_arrival=_day(5), actual_arrival=None,
        current_milestone="In transit, on schedule", last_update_time=datetime.now(UTC),
        delay_probability=0.15, predicted_delay_days_min=0.0, predicted_delay_days_max=1.0,
    )
    shipment_pacrim = Shipment(
        shipment_number="SHP-10355", po_id=po_pacrim.id, supplier_id=suppliers["SUP-PACRIM"].id,
        carrier="Maersk", transport_mode="ocean", origin="Ho Chi Minh City, VN", destination="Atlanta, US",
        departure_date=_day(-25), expected_arrival=_day(3), predicted_arrival=_day(6), actual_arrival=None,
        current_milestone="In transit - awaiting port slot", last_update_time=datetime.now(UTC),
        delay_probability=0.35, predicted_delay_days_min=2.0, predicted_delay_days_max=4.0,
    )
    shipment_kaiyuan = Shipment(
        shipment_number="SHP-33190", po_id=po_kaiyuan.id, supplier_id=suppliers["SUP-KAIYUAN"].id,
        carrier="Evergreen Marine", transport_mode="ocean", origin="Shenzhen, CN", destination="Chicago, US",
        departure_date=_day(-9), expected_arrival=_day(5), predicted_arrival=_day(15), actual_arrival=None,
        current_milestone="In transit - delayed departure at Yantian due to port congestion",
        last_update_time=datetime.now(UTC),
        delay_probability=0.7, predicted_delay_days_min=8.0, predicted_delay_days_max=12.0,
    )
    session.add_all([shipment_northbridge, shipment_acme, shipment_pacrim, shipment_kaiyuan])
    await session.flush()

    session.add_all(
        [
            ShipmentLine(shipment_id=shipment_northbridge.id, component_id=components["SKU-4471"].id, quantity=4000),
            ShipmentLine(shipment_id=shipment_acme.id, component_id=components["SKU-2210"].id, quantity=4000),
            ShipmentLine(shipment_id=shipment_pacrim.id, component_id=components["SKU-7788"].id, quantity=6500),
            ShipmentLine(shipment_id=shipment_kaiyuan.id, component_id=components["SKU-9042"].id, quantity=2500),
        ]
    )

    session.add_all(
        [
            InventoryItem(
                component_id=components["SKU-4471"].id, facility_id=facilities["FAC-DAL"].id,
                quantity_on_hand=150, quantity_allocated=50, safety_stock=200, incoming_qty=4000,
                incoming_expected_date=_day(11), incoming_predicted_date=_day(21), updated_at=datetime.now(UTC),
            ),
            InventoryItem(
                component_id=components["SKU-2210"].id, facility_id=facilities["FAC-LAX"].id,
                quantity_on_hand=3000, quantity_allocated=1500, safety_stock=1000, incoming_qty=4000,
                incoming_expected_date=_day(5), incoming_predicted_date=_day(5), updated_at=datetime.now(UTC),
            ),
            InventoryItem(
                component_id=components["SKU-7788"].id, facility_id=facilities["FAC-ATL"].id,
                quantity_on_hand=1200, quantity_allocated=400, safety_stock=800, incoming_qty=6500,
                incoming_expected_date=_day(3), incoming_predicted_date=_day(6), updated_at=datetime.now(UTC),
            ),
            InventoryItem(
                component_id=components["SKU-9042"].id, facility_id=facilities["FAC-CHI"].id,
                quantity_on_hand=300, quantity_allocated=100, safety_stock=250, incoming_qty=2500,
                incoming_expected_date=_day(5), incoming_predicted_date=_day(15), updated_at=datetime.now(UTC),
            ),
        ]
    )

    prod_1934 = ProductionOrder(
        order_number="PROD-1934", finished_product="Actuator Assembly Line A", facility_id=facilities["FAC-DAL"].id,
        planned_qty=1200, planned_start_date=_day(14), planned_completion_date=_day(18),
        customer_order_ref="CO-55210", revenue_at_risk=266_000.0,
    )
    prod_1941 = ProductionOrder(
        order_number="PROD-1941", finished_product="Actuator Assembly Line B", facility_id=facilities["FAC-DAL"].id,
        planned_qty=2000, planned_start_date=_day(20), planned_completion_date=_day(25),
        customer_order_ref="CO-55287", revenue_at_risk=444_000.0,
    )
    prod_noise = ProductionOrder(
        order_number="PROD-2010", finished_product="Bearing Kit C", facility_id=facilities["FAC-LAX"].id,
        planned_qty=500, planned_start_date=_day(3), planned_completion_date=_day(6),
        customer_order_ref="CO-55300", revenue_at_risk=60_000.0,
    )
    prod_6610 = ProductionOrder(
        order_number="PROD-6610", finished_product="Conveyor Drive Unit", facility_id=facilities["FAC-CHI"].id,
        planned_qty=1100, planned_start_date=_day(6), planned_completion_date=_day(10),
        customer_order_ref="CO-55410", revenue_at_risk=245_000.0,
    )
    session.add_all([prod_1934, prod_1941, prod_noise, prod_6610])
    await session.flush()

    session.add_all(
        [
            ProductionOrderComponent(production_order_id=prod_1934.id, component_id=components["SKU-4471"].id, qty_required=600),
            ProductionOrderComponent(production_order_id=prod_1941.id, component_id=components["SKU-4471"].id, qty_required=1400),
            ProductionOrderComponent(production_order_id=prod_noise.id, component_id=components["SKU-2210"].id, qty_required=800),
            ProductionOrderComponent(production_order_id=prod_6610.id, component_id=components["SKU-9042"].id, qty_required=550),
        ]
    )

    await session.flush()
    return {"suppliers": suppliers, "components": components}


def _row(
    source_pillar: str,
    entity_type: str,
    entity_id: str,
    entity_name: str,
    severity: str,
    title: str,
    description: str,
    confidence: float,
    created_at: datetime,
    raw_payload: dict | None = None,
) -> RiskEventORM:
    return RiskEventORM(
        id=str(uuid.uuid4()),
        source_pillar=source_pillar,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=entity_name,
        severity=severity,
        title=title,
        description=description,
        confidence=confidence,
        raw_payload=raw_payload or {},
        created_at=created_at,
    )


def _sku4471_story() -> list[RiskEventORM]:
    """The coherent, cross-pillar narrative behind the MVP demo scenario
    (doc §32): Northbridge Components' Monterrey Plant 2 -> SKU-4471 Control
    Module -> PO-8831 -> Shipment CN-24810 -> Dallas Assembly Plant."""
    return [
        _row(
            "nlp", "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "warning",
            "Labor unrest reported near Monterrey Plant 2",
            "Regional trade press reporting labor tension at Northbridge Components' Monterrey "
            "Plant 2, with a threatened work stoppage over a pending wage dispute.",
            0.7, _now_minus(days=6, hours=3),
            {"headline_source": "manufacturingdive.com"},
        ),
        _row(
            "forecasting", "sku", "SKU-4471", "Control Module", "warning",
            "Delay-risk forecast elevated for SKU-4471",
            "Gradient boosting lead-time model raised SKU-4471's forecast delay from 6 to 11 "
            "days after ingesting the latest Monterrey-Dallas lane transit-time data, crossing "
            "the warning threshold (>8 days forecast delay).",
            0.78, _now_minus(days=5, hours=10),
            {"forecast_delay_days": 11.2, "confidence_interval": [8.4, 14.1], "threshold_days": 8},
        ),
        _row(
            "vision", "facility", "FAC-DAL", "Dallas Assembly Plant", "info",
            "Increased dwell time in receiving zone B",
            "Camera 3 (receiving zone B) recorded pallets tagged for inbound Control Module "
            "stock lingering past the 20-minute threshold on 4 of the last 6 loop passes, "
            "consistent with a backlog rather than a single stalled forklift.",
            0.68, _now_minus(days=4, hours=14),
            {"zone": "receiving-B", "rule": "lingering_object", "avg_dwell_seconds": 1860},
        ),
        _row(
            "nlp", "supplier", "SUP-NORTHBRIDGE", "Northbridge Components", "critical",
            "Northbridge Components confirms Monterrey Plant 2 shutdown",
            "Northbridge Components issued a customer advisory confirming a temporary shutdown "
            "at Monterrey Plant 2 following an escalation of the labor dispute, with an unclear "
            "restart date for Control Module production.",
            0.91, _now_minus(days=2, hours=6),
            {"headline_source": "supplychaindive.com"},
        ),
        _row(
            "forecasting", "sku", "SKU-4471", "Control Module", "critical",
            "SKU-4471 delay forecast crosses critical threshold",
            "Updated forecast now puts SKU-4471 at 17.5 days expected delay (threshold for "
            "critical is 15 days), driven by the confirmed Monterrey Plant 2 shutdown and "
            "continued customs delay on Shipment CN-24810.",
            0.85, _now_minus(days=1, hours=9),
            {"forecast_delay_days": 17.5, "confidence_interval": [14.2, 20.9], "threshold_days": 15},
        ),
        _row(
            "vision", "facility", "FAC-DAL", "Dallas Assembly Plant", "warning",
            "Object count threshold exceeded in receiving zone B",
            "Camera 3 detected 14 pallet-sized objects simultaneously staged in receiving zone "
            "B (capacity threshold: 10), consistent with inbound backlog anticipating the "
            "delayed Northbridge Components shipment.",
            0.74, _now_minus(hours=15),
            {"zone": "receiving-B", "rule": "object_count_threshold", "count": 14, "threshold": 10},
        ),
    ]


def _sku9042_story() -> list[RiskEventORM]:
    """A second, standalone scenario (Kaiyuan Precision Fasteners -> SKU-9042
    Precision Weld Bracket -> PO-7742 -> Shipment SHP-33190 -> Chicago
    Fulfillment Center) - deliberately smaller and shorter than the Northbridge
    story so it reads as a distinct example, not a duplicate."""
    return [
        _row(
            "nlp", "supplier", "SUP-KAIYUAN", "Kaiyuan Precision Fasteners", "warning",
            "Port congestion delays Kaiyuan Precision Fasteners exports",
            "Trade press reporting extended vessel queues at Yantian port, delaying outbound "
            "container loading for Kaiyuan Precision Fasteners shipments bound for the US.",
            0.72, _now_minus(days=5, hours=4),
            {"headline_source": "theloadstar.com"},
        ),
        _row(
            "forecasting", "sku", "SKU-9042", "Precision Weld Bracket", "warning",
            "Delay-risk forecast elevated for SKU-9042",
            "Lead-time model raised SKU-9042's forecast delay to 10.4 days after ingesting the "
            "updated Shenzhen-Chicago lane transit data, crossing the warning threshold "
            "(>8 days forecast delay).",
            0.75, _now_minus(days=4, hours=9),
            {"forecast_delay_days": 10.4, "confidence_interval": [8.1, 12.9], "threshold_days": 8},
        ),
        _row(
            "vision", "facility", "FAC-CHI", "Chicago Fulfillment Center", "info",
            "Increased dwell time in receiving dock 2",
            "Camera 1 (receiving dock 2) recorded pallets tagged for inbound Precision Weld "
            "Bracket stock lingering past the 20-minute threshold on 3 of the last 6 loop "
            "passes, consistent with a backlog rather than a single stalled forklift.",
            0.65, _now_minus(days=3, hours=6),
            {"zone": "receiving-dock-2", "rule": "lingering_object", "avg_dwell_seconds": 1740},
        ),
        _row(
            "forecasting", "sku", "SKU-9042", "Precision Weld Bracket", "critical",
            "SKU-9042 delay forecast crosses critical threshold",
            "Updated forecast now puts SKU-9042 at 19.1 days expected delay (threshold for "
            "critical is 15 days), driven by continued port congestion delaying Shipment "
            "SHP-33190's departure from Yantian.",
            0.88, _now_minus(days=1, hours=3),
            {"forecast_delay_days": 19.1, "confidence_interval": [15.8, 22.4], "threshold_days": 15},
        ),
    ]


def _background_noise_events() -> list[RiskEventORM]:
    rng = random.Random(_RNG_SEED)
    events: list[RiskEventORM] = []

    skus = [("SKU-2210", "Precision Bearing Assembly"), ("SKU-7788", "Woven Textile Roll - Grade B")]
    suppliers = [
        ("SUP-NORTHWIND", "Northwind Electronics"),
        ("SUP-ACME", "Acme Components"),
        ("SUP-PACRIM", "PacRim Textiles"),
    ]
    facilities = [
        ("FAC-LAX", "Los Angeles Distribution Center"),
        ("FAC-ATL", "Atlanta Regional DC"),
        ("FAC-DAL", "Dallas Assembly Plant"),
    ]

    nlp_templates = [
        ("info", "Routine customs clearance delay reported", 0.55),
        ("warning", "Weather advisory issued for regional freight corridor", 0.62),
        ("info", "Carrier announces new capacity on trans-Pacific route", 0.5),
        ("warning", "Labor negotiation update at regional port authority", 0.6),
    ]
    forecasting_templates = [
        ("info", "Demand forecast within normal seasonal range", 0.6),
        ("warning", "Minor delay drift detected, monitoring", 0.58),
    ]
    vision_templates = [
        ("info", "Routine loop check: no anomalies detected", 0.6),
        ("info", "Brief object-count spike, resolved within threshold window", 0.55),
    ]

    for day_offset in range(13, 0, -1):
        ts = _now_minus(days=day_offset, hours=rng.uniform(0, 20))

        sku_id, sku_name = rng.choice(skus)
        sev, title, conf = rng.choice(forecasting_templates)
        events.append(
            _row(
                "forecasting", "sku", sku_id, sku_name, sev, title,
                f"Forecast check for {sku_name} ({sku_id}): {title.lower()}.",
                conf + rng.uniform(-0.05, 0.05), ts,
                {"forecast_delay_days": round(rng.uniform(2, 7), 1)},
            )
        )

        supplier_id, supplier_name = rng.choice(suppliers)
        sev, title, conf = rng.choice(nlp_templates)
        events.append(
            _row(
                "nlp", "supplier", supplier_id, supplier_name, sev, title,
                f"News scan flagged a mention of {supplier_name}: {title.lower()}.",
                conf + rng.uniform(-0.05, 0.05), ts - timedelta(hours=1),
                {"headline_source": rng.choice(
                    ["gcaptain.com", "theloadstar.com", "manufacturingdive.com", "porttechnology.org"]
                )},
            )
        )

        facility_id, facility_name = rng.choice(facilities)
        sev, title, conf = rng.choice(vision_templates)
        events.append(
            _row(
                "vision", "facility", facility_id, facility_name, sev, title,
                f"Camera loop at {facility_name}: {title.lower()}.",
                conf + rng.uniform(-0.05, 0.05), ts - timedelta(hours=2),
                {"zone": rng.choice(["receiving-A", "receiving-B", "yard-1"])},
            )
        )

    return events


async def _process_through_pipeline(session, rows: list[RiskEventORM]) -> None:
    """Runs every seeded event through the same entity-resolution + case-
    manager pipeline `event_bus` uses for live events, in chronological order,
    so a Risk Case (with impact + recommendations + timeline) already exists
    on first load instead of waiting for a pillar to re-detect it."""
    for row in sorted(rows, key=lambda r: r.created_at):
        session.add(row)
        await session.flush()
        match = await resolve_and_annotate(session, row)
        try:
            await handle_resolved_event(session, row, match)
        except Exception:
            logger.exception("seed: case manager failed to process event %s", row.id)


async def seed_if_empty() -> int:
    """Returns the number of risk events inserted (0 if already seeded)."""
    await asyncio.to_thread(run_migrations)
    async with async_session_factory() as session:
        count = (await session.execute(select(func.count()).select_from(Supplier))).scalar_one()
        if count > 0:
            logger.info("suppliers already has %s rows, skipping seed", count)
            return 0

        await _seed_users(session)
        await _seed_master_data(session)
        await session.commit()

    async with async_session_factory() as session:
        rows = _sku4471_story() + _sku9042_story() + _background_noise_events()
        await _process_through_pipeline(session, rows)
        await session.commit()
        logger.info("seeded %s historical demo events", len(rows))
        return len(rows)


async def reset_and_seed() -> int:
    """Wipes all seeded data and reseeds from scratch - used between demo calls."""
    await asyncio.to_thread(run_migrations)
    async with async_session_factory() as session:
        for model in (
            RiskCaseTimelineEntry, RiskCaseAffectedRecord, RiskCaseEvent, Recommendation, RiskCase,
            RiskEventORM, ForecastORM,
            ProductionOrderComponent, ProductionOrder, InventoryItem,
            ShipmentLine, Shipment, PurchaseOrderLine, PurchaseOrder,
            SupplierComponent, Component, SupplierFacility, Supplier, Facility,
            User,
        ):
            await session.execute(delete(model))
        await session.commit()

    return await seed_if_empty()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if "--reset" in sys.argv:
        asyncio.run(reset_and_seed())
    else:
        asyncio.run(seed_if_empty())
