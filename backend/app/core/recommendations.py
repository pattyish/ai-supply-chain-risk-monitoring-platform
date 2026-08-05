"""Rule-based recommendation generator (doc §18: "based on available records
and calculations, not generic AI suggestions"). Candidates are derived
directly from the case's actual impact numbers and linked records - there is
no LLM call in this path. Multiple options are always offered side-by-side
(§19) rather than a single "best" pick, each carrying its own cost/benefit
and an explicit assumption/risk note so a reviewer can see the trade-off.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.impact import ComponentImpact
from app.models.cases import Recommendation, RiskCase
from app.models.supply_chain import Component, Supplier, SupplierComponent

LOW_CONFIDENCE_THRESHOLD = 0.55


def _add(session: AsyncSession, case: RiskCase, **kwargs) -> None:
    session.add(Recommendation(case_id=case.id, created_at=datetime.now(UTC), **kwargs))


async def generate_recommendations(
    session: AsyncSession,
    case: RiskCase,
    impacts: list[ComponentImpact],
    *,
    supplier: Supplier | None,
    component: Component | None,
) -> None:
    total_shortage = sum(i.shortage_quantity for i in impacts)
    total_exposure = sum(i.financial_exposure for i in impacts)
    total_units_at_risk = sum(i.finished_units_at_risk for i in impacts)

    if supplier is not None:
        _add(
            session, case,
            action_type="contact_supplier",
            reason=f"{supplier.name} is the source of this disruption; direct contact is the fastest way to confirm scope.",
            estimated_cost="Low",
            estimated_benefit="Clarifies real recovery timeline within 1-2 business days.",
            expected_delay_reduction_days=0.0,
            operational_effect="No production change; informational only.",
            assumptions="Assumes the supplier is reachable and willing to disclose an accurate recovery estimate.",
            risks="Supplier estimate may be optimistic or incomplete.",
            confidence=0.8,
            required_approver_role="procurement_manager",
        )
        _add(
            session, case,
            action_type="request_recovery_plan",
            reason=f"Formal recovery-plan request creates an accountable, dated commitment from {supplier.name}.",
            estimated_cost="Low",
            estimated_benefit="Establishes a committed recovery date to plan production around.",
            expected_delay_reduction_days=0.0,
            operational_effect="No immediate operational change.",
            assumptions="Assumes supplier will respond within the standard escalation window.",
            risks="Recovery plan could still slip without a contractual penalty.",
            confidence=0.65,
            required_approver_role="procurement_manager",
        )

    if total_shortage > 0:
        # How many days the incoming shipment(s) would need to be pulled in
        # by to actually land at/before the first shortage date - a flat
        # constant here would let this recommendation claim "removes the
        # shortage" while the simulated what-if number quietly disagreed.
        expedite_gap_days = max(
            (
                (i.predicted_arrival_date - i.shortage_start_date).days
                for i in impacts
                if i.predicted_arrival_date and i.shortage_start_date
                and i.predicted_arrival_date > i.shortage_start_date
            ),
            default=5.0,
        )
        _add(
            session, case,
            action_type="expedite_full_shipment",
            reason=f"A projected shortage of {total_shortage} units puts {total_units_at_risk} finished units at risk; expediting the full shipment removes the shortage.",
            estimated_cost="High",
            estimated_benefit=f"Avoids essentially all of the ~${total_exposure:,.0f} exposure and the full {total_units_at_risk}-unit production risk.",
            expected_delay_reduction_days=float(expedite_gap_days),
            operational_effect="Requires carrier/customs expedite fees; no production schedule change needed.",
            assumptions="Assumes an expedite slot is available with the current carrier on short notice.",
            risks="Expensive; may not be available for ocean freight at short notice.",
            confidence=0.6,
            required_approver_role="supply_chain_manager",
        )
        _add(
            session, case,
            action_type="expedite_partial_shipment",
            reason="Expediting only the highest-priority production order's requirement is materially cheaper than a full expedite.",
            estimated_cost="Medium",
            estimated_benefit="Protects the earliest at-risk production order; remaining quantity still arrives on the original (late) schedule.",
            expected_delay_reduction_days=2.0,
            operational_effect="Partial air-freight split from the main ocean shipment.",
            assumptions="Assumes the shipment can be split at origin without re-booking the whole load.",
            risks="Later production orders remain exposed to the original delay.",
            confidence=0.6,
            required_approver_role="supply_chain_manager",
        )
        _add(
            session, case,
            action_type="reallocate_inventory",
            reason="Shifting available stock from a lower-priority order protects the highest-priority production order at no additional cost.",
            estimated_cost="Low",
            estimated_benefit="Protects the earliest/highest-value production order immediately.",
            expected_delay_reduction_days=0.0,
            operational_effect="Creates or worsens a shortage on whichever order the inventory is pulled from.",
            assumptions="Assumes at least one lower-priority order can absorb the delay instead.",
            risks="Simply moves the shortage rather than resolving it.",
            confidence=0.55,
            required_approver_role="production_planner",
        )
        _add(
            session, case,
            action_type="reschedule_production",
            reason="Pushing the affected production order(s) out to match the predicted arrival date avoids a line stoppage.",
            estimated_cost="Low",
            estimated_benefit="Avoids an unplanned production stoppage; keeps the line running on other orders.",
            expected_delay_reduction_days=0.0,
            operational_effect="Delays the finished-goods date for the affected order(s), which may affect a customer commitment.",
            assumptions="Assumes downstream customer commitments can absorb the same delay as the component.",
            risks="May itself breach a customer commitment date.",
            confidence=0.6,
            required_approver_role="production_planner",
        )

    if supplier is not None and (supplier.single_source or total_shortage > 0) and component is not None:
        alt_stmt = select(SupplierComponent).where(
            SupplierComponent.component_id == component.id, SupplierComponent.is_alternate.is_(True)
        )
        alternates = (await session.execute(alt_stmt)).scalars().all()
        if alternates:
            _add(
                session, case,
                action_type="review_alternate_supplier",
                reason=(
                    f"{supplier.name} is a single-source supplier for {component.sku}"
                    if supplier.single_source
                    else f"A projected shortage makes it worth qualifying an alternate for {component.sku}"
                ) + f"; {len(alternates)} pre-vetted alternate(s) are on file.",
                estimated_cost="Medium",
                estimated_benefit="Reduces single-source dependency for future disruptions; not a fix for this specific shortage.",
                expected_delay_reduction_days=0.0,
                operational_effect="Requires supplier qualification/approval before any order can be placed.",
                assumptions="Assumes the alternate's on-file lead time and cost are still current.",
                risks="Qualification may take longer than this disruption's timeline.",
                confidence=0.5,
                required_approver_role="procurement_manager",
            )

    dismiss_confidence = case.confidence
    if dismiss_confidence < LOW_CONFIDENCE_THRESHOLD:
        _add(
            session, case,
            action_type="dismiss_low_relevance",
            reason=f"Detection confidence ({dismiss_confidence:.2f}) is below the {LOW_CONFIDENCE_THRESHOLD} review threshold.",
            estimated_cost="None",
            estimated_benefit="Avoids spending review time on a likely false positive.",
            expected_delay_reduction_days=0.0,
            operational_effect="No operational change.",
            assumptions="Assumes no corroborating high-confidence event arrives.",
            risks="Could dismiss a genuine early signal.",
            confidence=1.0 - dismiss_confidence,
            required_approver_role="supply_chain_manager",
        )

    _add(
        session, case,
        action_type="continue_monitoring",
        reason="Always available as a baseline: keep watching for corroborating or escalating signals before committing cost.",
        estimated_cost="None",
        estimated_benefit="No immediate cost; preserves optionality.",
        expected_delay_reduction_days=0.0,
        operational_effect="No operational change.",
        assumptions="Assumes the situation does not deteriorate faster than the next monitoring cycle.",
        risks="Production risk remains if the situation worsens before the next review.",
        confidence=0.9,
        required_approver_role="supply_chain_manager",
    )
