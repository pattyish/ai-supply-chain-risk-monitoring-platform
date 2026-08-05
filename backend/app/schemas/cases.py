"""Read/write schemas for Risk Cases (doc §15, §26) and Recommendations
(§18). `RiskCaseDetail` is deliberately the most complete shape in the API -
it assembles everything the big case-detail page needs in one response."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.core.event_schema import RiskEvent
from app.schemas.supply_chain import (
    ComponentImpactOut,
    ComponentSummary,
    ProductionOrderSummary,
    PurchaseOrderSummary,
    ShipmentSummary,
    SupplierSummary,
)
from app.schemas.users import UserSummary


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    action_type: str
    reason: str
    estimated_cost: str
    estimated_benefit: str
    expected_delay_reduction_days: float
    operational_effect: str
    assumptions: str
    risks: str
    confidence: float
    required_approver_role: str
    status: str
    created_at: datetime
    # What-if simulation: the case's total shortage/exposure if this
    # recommendation were adopted, vs. the case's current baseline. Null when
    # the recommendation has no modeled delay-reduction effect (e.g.
    # "contact_supplier" is informational only).
    simulated_shortage_quantity: int | None = None
    simulated_financial_exposure: float | None = None


class TimelineEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    entry_type: str
    actor: UserSummary | None = None
    description: str
    previous_value: str | None
    new_value: str | None
    created_at: datetime


class RiskCaseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    case_number: str
    title: str
    severity: str
    status: str
    owner: UserSummary | None = None
    due_date: date | None
    financial_exposure: float
    confidence: float
    priority_score: float
    created_at: datetime
    updated_at: datetime


class RiskCaseDetail(RiskCaseSummary):
    summary: str
    outcome_status: str | None = None
    outcome_notes: str = ""
    outcome_recorded_at: datetime | None = None
    primary_event: RiskEvent | None = None
    affected_suppliers: list[SupplierSummary] = []
    affected_components: list[ComponentSummary] = []
    affected_purchase_orders: list[PurchaseOrderSummary] = []
    affected_shipments: list[ShipmentSummary] = []
    affected_production_orders: list[ProductionOrderSummary] = []
    impacts: list[ComponentImpactOut] = []
    recommendations: list[RecommendationOut] = []
    evidence: list[RiskEvent] = []
    timeline: list[TimelineEntryOut] = []


class CaseUpdateRequest(BaseModel):
    status: str | None = None
    owner_user_id: int | None = None
    outcome_status: str | None = None
    outcome_notes: str | None = None


class RecommendationSelectRequest(BaseModel):
    status: str


class OutcomeSummary(BaseModel):
    closed_cases: int
    outcomes_recorded: int
    confirmed: int
    partially_materialized: int
    false_positive: int
    accuracy_rate: float | None
