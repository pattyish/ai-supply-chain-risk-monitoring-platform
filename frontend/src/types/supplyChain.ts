// TS mirror of app/schemas/supply_chain.py - the connected supply-chain
// records every Risk Case links to. Keep in sync with the backend schemas.

export interface SupplierFacilitySummary {
  id: number;
  name: string;
  country: string;
  location: string;
}

export interface AlternateSupplierInfo {
  name: string;
  lead_time_days: number;
  relative_cost: string;
}

export interface SupplierSummary {
  id: number;
  code: string;
  name: string;
  status: string;
  country: string;
  risk_level: string;
  criticality: string;
  single_source: boolean;
}

export interface SupplierDetail extends SupplierSummary {
  facilities: SupplierFacilitySummary[];
  components_supplied: ComponentSummary[];
  open_purchase_orders: PurchaseOrderSummary[];
  active_shipments: ShipmentSummary[];
  alternate_suppliers: AlternateSupplierInfo[];
}

export interface ComponentSummary {
  id: number;
  sku: string;
  name: string;
  criticality: string;
  safety_stock: number;
  unit_value: number;
  primary_supplier_id: number | null;
  primary_supplier_name: string | null;
}

export interface ComponentImpactOut {
  quantity_on_hand: number;
  quantity_allocated: number;
  quantity_available: number;
  safety_stock: number;
  incoming_qty: number;
  predicted_arrival_date: string | null;
  projected_runout_date: string | null;
  shortage_quantity: number;
  finished_units_at_risk: number;
  financial_exposure: number;
}

export interface ComponentDetail extends ComponentSummary {
  alternate_suppliers: AlternateSupplierInfo[];
  inventory: InventoryItemOut[];
  open_purchase_orders: PurchaseOrderSummary[];
  active_shipments: ShipmentSummary[];
  related_production_orders: ProductionOrderSummary[];
  impact: ComponentImpactOut | null;
}

export interface PurchaseOrderSummary {
  id: number;
  po_number: string;
  supplier_id: number;
  supplier_name: string | null;
  order_date: string;
  required_date: string;
  expected_delivery_date: string;
  status: string;
}

export interface PurchaseOrderLineOut {
  id: number;
  component_id: number;
  component_sku: string | null;
  ordered_qty: number;
  received_qty: number;
  outstanding_qty: number;
}

export interface PurchaseOrderDetail extends PurchaseOrderSummary {
  lines: PurchaseOrderLineOut[];
  shipments: ShipmentSummary[];
}

export interface ShipmentSummary {
  id: number;
  shipment_number: string;
  supplier_id: number;
  supplier_name: string | null;
  po_id: number | null;
  carrier: string;
  transport_mode: string;
  origin: string;
  destination: string;
  departure_date: string | null;
  expected_arrival: string;
  predicted_arrival: string;
  actual_arrival: string | null;
  current_milestone: string;
  last_update_time: string;
  delay_probability: number;
  predicted_delay_days_min: number;
  predicted_delay_days_max: number;
}

export interface ShipmentLineOut {
  id: number;
  component_id: number;
  component_sku: string | null;
  quantity: number;
}

export interface ShipmentDetail extends ShipmentSummary {
  lines: ShipmentLineOut[];
  po: PurchaseOrderSummary | null;
}

export interface InventoryItemOut {
  id: number;
  component_id: number;
  component_sku: string | null;
  component_name: string | null;
  facility_id: number;
  facility_name: string | null;
  quantity_on_hand: number;
  quantity_allocated: number;
  quantity_available: number;
  safety_stock: number;
  incoming_qty: number;
  incoming_expected_date: string | null;
  incoming_predicted_date: string | null;
  projected_runout_date: string | null;
  updated_at: string;
}

export interface ProductionOrderComponentOut {
  component_id: number;
  component_sku: string | null;
  component_name: string | null;
  qty_required: number;
  qty_available: number | null;
}

export type ProductionRiskStatus = "on_track" | "at_risk";

export interface ProductionOrderSummary {
  id: number;
  order_number: string;
  finished_product: string;
  facility_id: number;
  facility_name: string | null;
  planned_qty: number;
  planned_start_date: string;
  planned_completion_date: string;
  customer_order_ref: string;
  revenue_at_risk: number;
  risk_status: ProductionRiskStatus;
}

export interface ProductionOrderDetail extends ProductionOrderSummary {
  components: ProductionOrderComponentOut[];
}
