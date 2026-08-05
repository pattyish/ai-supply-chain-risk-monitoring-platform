// TS mirror of app/schemas/cases.py - Risk Cases and Recommendations.

import type { RiskEvent } from "./events";
import type {
  ComponentImpactOut,
  ComponentSummary,
  ProductionOrderSummary,
  PurchaseOrderSummary,
  ShipmentSummary,
  SupplierSummary,
} from "./supplyChain";

export type CaseStatus =
  | "new"
  | "under_review"
  | "action_required"
  | "awaiting_approval"
  | "monitoring"
  | "resolved"
  | "dismissed";

export type RecommendationStatus = "proposed" | "selected" | "dismissed";

export type OutcomeStatus = "confirmed" | "partially_materialized" | "false_positive";

export interface OutcomeSummary {
  closed_cases: number;
  outcomes_recorded: number;
  confirmed: number;
  partially_materialized: number;
  false_positive: number;
  accuracy_rate: number | null;
}

export interface UserSummary {
  id: number;
  name: string;
  email: string;
  role: string;
}

export interface RecommendationOut {
  id: number;
  action_type: string;
  reason: string;
  estimated_cost: string;
  estimated_benefit: string;
  expected_delay_reduction_days: number;
  operational_effect: string;
  assumptions: string;
  risks: string;
  confidence: number;
  required_approver_role: string;
  status: RecommendationStatus;
  created_at: string;
  simulated_shortage_quantity: number | null;
  simulated_financial_exposure: number | null;
}

export interface TimelineEntryOut {
  id: number;
  entry_type: string;
  actor: UserSummary | null;
  description: string;
  previous_value: string | null;
  new_value: string | null;
  created_at: string;
}

export interface RiskCaseSummary {
  id: number;
  case_number: string;
  title: string;
  severity: "info" | "warning" | "critical";
  status: CaseStatus;
  owner: UserSummary | null;
  due_date: string | null;
  financial_exposure: number;
  confidence: number;
  priority_score: number;
  created_at: string;
  updated_at: string;
}

export interface RiskCaseDetail extends RiskCaseSummary {
  summary: string;
  outcome_status: OutcomeStatus | null;
  outcome_notes: string;
  outcome_recorded_at: string | null;
  primary_event: RiskEvent | null;
  affected_suppliers: SupplierSummary[];
  affected_components: ComponentSummary[];
  affected_purchase_orders: PurchaseOrderSummary[];
  affected_shipments: ShipmentSummary[];
  affected_production_orders: ProductionOrderSummary[];
  impacts: ComponentImpactOut[];
  recommendations: RecommendationOut[];
  evidence: RiskEvent[];
  timeline: TimelineEntryOut[];
}
