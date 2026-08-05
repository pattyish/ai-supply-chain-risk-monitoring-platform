"""Real supply-chain master data: the relationship spine every risk event,
forecast, and risk case now connects to -
Supplier -> SupplierFacility -> Component -> PurchaseOrder -> Shipment ->
InventoryItem -> ProductionOrder.

Every table has a human-readable, unique "code" column (e.g. `SUP-NORTHBRIDGE`,
`SKU-4471`, `PO-8831`) matching the string convention `RiskEvent.entity_id`
already uses, so `entity_resolution.py` can match on it directly. Internal
autoincrement `id` primary keys back the real foreign keys between tables.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(32), default="active")
    country: Mapped[str] = mapped_column(String(64), default="")
    risk_level: Mapped[str] = mapped_column(String(16), default="low")
    criticality: Mapped[str] = mapped_column(String(16), default="standard")
    single_source: Mapped[bool] = mapped_column(Boolean, default=False)

    facilities: Mapped[list[SupplierFacility]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan"
    )


class SupplierFacility(Base):
    __tablename__ = "supplier_facilities"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    name: Mapped[str] = mapped_column(String(256))
    country: Mapped[str] = mapped_column(String(64), default="")
    location: Mapped[str] = mapped_column(String(256), default="")

    supplier: Mapped[Supplier] = relationship(back_populates="facilities")


class Facility(Base):
    """An internal facility (warehouse/plant) - what Vision cameras watch and
    where production orders/inventory live, as opposed to a `SupplierFacility`.
    """

    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    country: Mapped[str] = mapped_column(String(64), default="")


class Component(Base):
    __tablename__ = "components"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    criticality: Mapped[str] = mapped_column(String(16), default="standard")
    primary_supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True)
    safety_stock: Mapped[int] = mapped_column(Integer, default=0)
    unit_value: Mapped[float] = mapped_column(Float, default=0.0)

    primary_supplier: Mapped[Supplier | None] = relationship()


class SupplierComponent(Base):
    """Join table: which suppliers can supply which components, and whether
    they're the primary or an alternate source."""

    __tablename__ = "supplier_components"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    is_alternate: Mapped[bool] = mapped_column(Boolean, default=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=0)
    relative_cost: Mapped[str] = mapped_column(String(16), default="")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    po_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    order_date: Mapped[date] = mapped_column(Date)
    required_date: Mapped[date] = mapped_column(Date)
    expected_delivery_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="open")

    supplier: Mapped[Supplier] = relationship()
    lines: Mapped[list[PurchaseOrderLine]] = relationship(cascade="all, delete-orphan")


class PurchaseOrderLine(Base):
    __tablename__ = "purchase_order_lines"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    po_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id"))
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    ordered_qty: Mapped[int] = mapped_column(Integer)
    received_qty: Mapped[int] = mapped_column(Integer, default=0)

    component: Mapped[Component] = relationship()


class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shipment_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    po_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_orders.id"), nullable=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    carrier: Mapped[str] = mapped_column(String(128), default="")
    transport_mode: Mapped[str] = mapped_column(String(32), default="ocean")
    origin: Mapped[str] = mapped_column(String(128), default="")
    destination: Mapped[str] = mapped_column(String(128), default="")
    departure_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_arrival: Mapped[date] = mapped_column(Date)
    predicted_arrival: Mapped[date] = mapped_column(Date)
    actual_arrival: Mapped[date | None] = mapped_column(Date, nullable=True)
    current_milestone: Mapped[str] = mapped_column(String(128), default="")
    last_update_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    delay_probability: Mapped[float] = mapped_column(Float, default=0.0)
    predicted_delay_days_min: Mapped[float] = mapped_column(Float, default=0.0)
    predicted_delay_days_max: Mapped[float] = mapped_column(Float, default=0.0)

    supplier: Mapped[Supplier] = relationship()
    po: Mapped[PurchaseOrder | None] = relationship()
    lines: Mapped[list[ShipmentLine]] = relationship(cascade="all, delete-orphan")


class ShipmentLine(Base):
    __tablename__ = "shipment_lines"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id"))
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    quantity: Mapped[int] = mapped_column(Integer)

    component: Mapped[Component] = relationship()


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id"))
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    quantity_allocated: Mapped[int] = mapped_column(Integer, default=0)
    safety_stock: Mapped[int] = mapped_column(Integer, default=0)
    incoming_qty: Mapped[int] = mapped_column(Integer, default=0)
    incoming_expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    incoming_predicted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    component: Mapped[Component] = relationship()
    facility: Mapped[Facility] = relationship()


class ProductionOrder(Base):
    __tablename__ = "production_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    finished_product: Mapped[str] = mapped_column(String(256))
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id"))
    planned_qty: Mapped[int] = mapped_column(Integer)
    planned_start_date: Mapped[date] = mapped_column(Date)
    planned_completion_date: Mapped[date] = mapped_column(Date)
    customer_order_ref: Mapped[str] = mapped_column(String(128), default="")
    revenue_at_risk: Mapped[float] = mapped_column(Float, default=0.0)

    facility: Mapped[Facility] = relationship()
    components: Mapped[list[ProductionOrderComponent]] = relationship(cascade="all, delete-orphan")


class ProductionOrderComponent(Base):
    __tablename__ = "production_order_components"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    production_order_id: Mapped[int] = mapped_column(ForeignKey("production_orders.id"))
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"))
    qty_required: Mapped[int] = mapped_column(Integer)

    component: Mapped[Component] = relationship()
