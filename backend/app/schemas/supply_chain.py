"""Read schemas for the connected supply-chain data model (doc §5-10). List
endpoints return the `*Summary` shapes; detail endpoints return `*Detail`,
which nests the related records each doc section asks the page to show.
Derived/calculated fields (impact, risk status) are computed by the API
routers via `app/core/impact.py` and attached onto these shapes rather than
being mapped directly off the ORM.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class SupplierFacilitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    country: str
    location: str


class AlternateSupplierInfo(BaseModel):
    name: str
    lead_time_days: int
    relative_cost: str


class SupplierSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    status: str
    country: str
    risk_level: str
    criticality: str
    single_source: bool


class ComponentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    criticality: str
    safety_stock: int
    unit_value: float
    primary_supplier_id: int | None
    primary_supplier_name: str | None = None


class PurchaseOrderSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    po_number: str
    supplier_id: int
    supplier_name: str | None = None
    order_date: date
    required_date: date
    expected_delivery_date: date
    status: str


class PurchaseOrderLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    component_id: int
    component_sku: str | None = None
    ordered_qty: int
    received_qty: int
    outstanding_qty: int = 0


class ShipmentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    shipment_number: str
    supplier_id: int
    supplier_name: str | None = None
    po_id: int | None
    carrier: str
    transport_mode: str
    origin: str
    destination: str
    departure_date: date | None
    expected_arrival: date
    predicted_arrival: date
    actual_arrival: date | None
    current_milestone: str
    last_update_time: datetime
    delay_probability: float
    predicted_delay_days_min: float
    predicted_delay_days_max: float


class ShipmentLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    component_id: int
    component_sku: str | None = None
    quantity: int


class InventoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    component_id: int
    component_sku: str | None = None
    component_name: str | None = None
    facility_id: int
    facility_name: str | None = None
    quantity_on_hand: int
    quantity_allocated: int
    quantity_available: int = 0
    safety_stock: int
    incoming_qty: int
    incoming_expected_date: date | None
    incoming_predicted_date: date | None
    projected_runout_date: date | None = None
    updated_at: datetime


class ProductionOrderComponentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    component_id: int
    component_sku: str | None = None
    component_name: str | None = None
    qty_required: int
    qty_available: int | None = None


class ProductionOrderSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    finished_product: str
    facility_id: int
    facility_name: str | None = None
    planned_qty: int
    planned_start_date: date
    planned_completion_date: date
    customer_order_ref: str
    revenue_at_risk: float
    risk_status: str = "on_track"


class ComponentImpactOut(BaseModel):
    quantity_on_hand: int
    quantity_allocated: int
    quantity_available: int
    safety_stock: int
    incoming_qty: int
    predicted_arrival_date: date | None
    projected_runout_date: date | None
    shortage_quantity: int
    finished_units_at_risk: int
    financial_exposure: float


class SupplierDetail(SupplierSummary):
    facilities: list[SupplierFacilitySummary] = []
    components_supplied: list[ComponentSummary] = []
    open_purchase_orders: list[PurchaseOrderSummary] = []
    active_shipments: list[ShipmentSummary] = []
    alternate_suppliers: list[AlternateSupplierInfo] = []


class ComponentDetail(ComponentSummary):
    alternate_suppliers: list[AlternateSupplierInfo] = []
    inventory: list[InventoryItemOut] = []
    open_purchase_orders: list[PurchaseOrderSummary] = []
    active_shipments: list[ShipmentSummary] = []
    related_production_orders: list[ProductionOrderSummary] = []
    impact: ComponentImpactOut | None = None


class PurchaseOrderDetail(PurchaseOrderSummary):
    lines: list[PurchaseOrderLineOut] = []
    shipments: list[ShipmentSummary] = []


class ShipmentDetail(ShipmentSummary):
    lines: list[ShipmentLineOut] = []
    po: PurchaseOrderSummary | None = None


class ProductionOrderDetail(ProductionOrderSummary):
    components: list[ProductionOrderComponentOut] = []
