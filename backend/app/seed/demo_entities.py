"""Canonical demo reference data shared by the forecasting pillar's synthetic
dataset and the seed script's real ORM rows, so pillar output and the
connected data model always talk about the same facilities/suppliers/SKUs.
The full business-record detail (purchase orders, shipments, inventory,
production orders, users) lives only in `seed_demo_data.py` now - this module
stays intentionally small, since it's consumed by code that only needs an id
+ display name (the forecasting model, vision's clip-to-facility map).
"""

from __future__ import annotations

FACILITIES = [
    {"id": "FAC-LAX", "name": "Los Angeles Distribution Center"},
    {"id": "FAC-ATL", "name": "Atlanta Regional DC"},
    {"id": "FAC-DAL", "name": "Dallas Assembly Plant"},
]

SUPPLIERS = [
    {"id": "SUP-NORTHBRIDGE", "name": "Northbridge Components"},
    {"id": "SUP-NORTHWIND", "name": "Northwind Electronics"},
    {"id": "SUP-ACME", "name": "Acme Components"},
    {"id": "SUP-PACRIM", "name": "PacRim Textiles"},
]

# Each SKU is sourced from one primary supplier over one primary lane, and
# shipped into one internal facility - this is the "story" the agent and the
# case narrative are built around. SKU-4471 is the primary MVP demo scenario
# (see docs/DEMO_SCRIPT.md): Northbridge Components -> Monterrey Plant 2 ->
# PO-8831 -> Shipment CN-24810 -> Dallas Assembly Plant -> production orders
# PROD-1934 / PROD-1941.
SKUS = [
    {
        "id": "SKU-4471",
        "name": "Control Module",
        "supplier_id": "SUP-NORTHBRIDGE",
        "lane_id": "LANE-MX-DAL",
        "facility_id": "FAC-DAL",
    },
    {
        "id": "SKU-2210",
        "name": "Precision Bearing Assembly",
        "supplier_id": "SUP-ACME",
        "lane_id": "LANE-CN-LAX",
        "facility_id": "FAC-LAX",
    },
    {
        "id": "SKU-7788",
        "name": "Woven Textile Roll - Grade B",
        "supplier_id": "SUP-PACRIM",
        "lane_id": "LANE-VN-ATL",
        "facility_id": "FAC-ATL",
    },
]

LANES = [
    {"id": "LANE-MX-DAL", "name": "Monterrey, MX -> Dallas, US"},
    {"id": "LANE-CN-LAX", "name": "Shanghai, CN -> Los Angeles, US"},
    {"id": "LANE-VN-ATL", "name": "Ho Chi Minh City, VN -> Atlanta, US"},
]


def get_sku(sku_id: str) -> dict | None:
    return next((s for s in SKUS if s["id"] == sku_id), None)


def get_supplier(supplier_id: str) -> dict | None:
    return next((s for s in SUPPLIERS if s["id"] == supplier_id), None)
