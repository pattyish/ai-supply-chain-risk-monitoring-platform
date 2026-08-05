import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getCase, getUsers, selectRecommendation, updateCase } from "../api/client";
import { AgentPanel } from "../components/AgentPanel";
import { AlertFeed, PILLAR_LABEL } from "../components/AlertFeed";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { Timeline } from "../components/Timeline";
import type { CaseStatus, OutcomeStatus, RiskCaseDetail } from "../types/cases";
import type { UserSummary } from "../types/cases";

const CASE_STATUSES: CaseStatus[] = [
  "new", "under_review", "action_required", "awaiting_approval", "monitoring", "resolved", "dismissed",
];

const OUTCOME_OPTIONS: { value: OutcomeStatus; label: string; hint: string }[] = [
  { value: "confirmed", label: "Confirmed", hint: "The predicted risk materialized as expected." },
  { value: "partially_materialized", label: "Partially materialized", hint: "Some impact occurred, but less than predicted." },
  { value: "false_positive", label: "False positive", hint: "The predicted risk never materialized." },
];

const OUTCOME_LABEL: Record<OutcomeStatus, string> = {
  confirmed: "Confirmed",
  partially_materialized: "Partially materialized",
  false_positive: "False positive",
};

export function RiskCaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [riskCase, setRiskCase] = useState<RiskCaseDetail | null>(null);
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingRecommendationId, setSavingRecommendationId] = useState<number | null>(null);
  const [outcomeDraftFor, setOutcomeDraftFor] = useState<CaseStatus | null>(null);
  const [draftOutcomeStatus, setDraftOutcomeStatus] = useState<OutcomeStatus | "">("");
  const [draftOutcomeNotes, setDraftOutcomeNotes] = useState("");
  const [savingOutcome, setSavingOutcome] = useState(false);

  const load = useCallback(() => {
    if (!id) return;
    setLoading(true);
    return getCase(id)
      .then(setRiskCase)
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    load();
    getUsers().then(setUsers);
  }, [load]);

  async function handleStatusChange(status: CaseStatus) {
    if (!id) return;
    if (status === "resolved" || status === "dismissed") {
      // Closing a case is the moment to record whether the predicted risk
      // actually materialized - hold off on the status write until that's
      // captured, rather than silently losing the chance to ask.
      setDraftOutcomeStatus("");
      setDraftOutcomeNotes("");
      setOutcomeDraftFor(status);
      return;
    }
    await updateCase(id, { status });
    await load();
  }

  function openOutcomeEditor() {
    if (!riskCase) return;
    setDraftOutcomeStatus((riskCase.outcome_status as OutcomeStatus) ?? "");
    setDraftOutcomeNotes(riskCase.outcome_notes);
    setOutcomeDraftFor(riskCase.status);
  }

  async function handleConfirmOutcome() {
    if (!id || !outcomeDraftFor || !draftOutcomeStatus) return;
    setSavingOutcome(true);
    try {
      await updateCase(id, {
        status: outcomeDraftFor,
        outcome_status: draftOutcomeStatus,
        outcome_notes: draftOutcomeNotes,
      });
      setOutcomeDraftFor(null);
      await load();
    } finally {
      setSavingOutcome(false);
    }
  }

  function handleCancelOutcome() {
    setOutcomeDraftFor(null);
  }

  async function handleOwnerChange(ownerUserId: number) {
    if (!id) return;
    await updateCase(id, { owner_user_id: ownerUserId });
    await load();
  }

  async function handleRecommendation(recommendationId: number, status: "selected" | "dismissed") {
    if (!id) return;
    setSavingRecommendationId(recommendationId);
    try {
      await selectRecommendation(id, recommendationId, status);
      await load();
    } finally {
      setSavingRecommendationId(null);
    }
  }

  if (loading && !riskCase) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!riskCase) return <p className="text-sm text-slate-400">Case not found.</p>;

  return (
    <div className="space-y-6">
      {/* Case header */}
      <div className="rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{riskCase.title}</h1>
          <span className="text-xs text-slate-400">{riskCase.case_number}</span>
          <SeverityBadge severity={riskCase.severity} />
          <StatusBadge status={riskCase.status} />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-500">
          <label className="flex items-center gap-1.5">
            Status:
            <select
              value={riskCase.status}
              onChange={(e) => handleStatusChange(e.target.value as CaseStatus)}
              className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              {CASE_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-1.5">
            Owner:
            <select
              value={riskCase.owner?.id ?? ""}
              onChange={(e) => e.target.value && handleOwnerChange(Number(e.target.value))}
              className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">Unassigned</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} ({u.role.replaceAll("_", " ")})
                </option>
              ))}
            </select>
          </label>
          <span>Due: {riskCase.due_date ?? "not set"}</span>
          <span>Confidence: {Math.round(riskCase.confidence * 100)}%</span>
          <span className="font-medium text-slate-700 dark:text-slate-300">
            Exposure: ${riskCase.financial_exposure.toLocaleString()}
          </span>
        </div>

        {outcomeDraftFor === null && riskCase.outcome_status && (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-500">
            Outcome: <span className="font-medium text-slate-700 dark:text-slate-300">{OUTCOME_LABEL[riskCase.outcome_status]}</span>
            {riskCase.outcome_notes && ` - ${riskCase.outcome_notes}`}
            <button
              type="button"
              onClick={openOutcomeEditor}
              className="ml-2 text-blue-600 hover:underline dark:text-blue-400"
            >
              Edit
            </button>
          </p>
        )}
        {outcomeDraftFor === null &&
          !riskCase.outcome_status &&
          (riskCase.status === "resolved" || riskCase.status === "dismissed") && (
            <p className="mt-2 text-xs text-slate-500 dark:text-slate-500">
              No outcome recorded yet.{" "}
              <button
                type="button"
                onClick={openOutcomeEditor}
                className="text-blue-600 hover:underline dark:text-blue-400"
              >
                Record outcome
              </button>
            </p>
          )}

        {outcomeDraftFor !== null && (
          <div className="mt-3 rounded-md border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-800/60">
            <p className="text-xs font-medium text-slate-700 dark:text-slate-300">
              Before closing this case: did the predicted risk actually materialize?
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {OUTCOME_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  title={opt.hint}
                  onClick={() => setDraftOutcomeStatus(opt.value)}
                  className={`rounded-full border px-3 py-1 text-xs ${
                    draftOutcomeStatus === opt.value
                      ? "border-blue-500 bg-blue-50 text-blue-700 dark:border-blue-500 dark:bg-blue-900/30 dark:text-blue-300"
                      : "border-slate-300 text-slate-600 hover:border-blue-300 dark:border-slate-600 dark:text-slate-300"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
            <textarea
              value={draftOutcomeNotes}
              onChange={(e) => setDraftOutcomeNotes(e.target.value)}
              placeholder="Optional notes - what actually happened?"
              rows={2}
              className="mt-2 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                onClick={handleConfirmOutcome}
                disabled={!draftOutcomeStatus || savingOutcome}
                className="rounded-md border border-blue-300 bg-blue-50 px-2.5 py-1 text-xs text-blue-700 hover:bg-blue-100 disabled:opacity-50 dark:border-blue-700 dark:bg-blue-900/30 dark:text-blue-300"
              >
                {riskCase.status === outcomeDraftFor ? "Save outcome" : `Close case as ${outcomeDraftFor}`}
              </button>
              <button
                type="button"
                onClick={handleCancelOutcome}
                disabled={savingOutcome}
                className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Executive summary / what happened */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Executive summary</h2>
        <p className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-300 dark:shadow-none">
          {riskCase.summary}
        </p>
        {riskCase.primary_event && (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-500">
            What happened: <span className="font-medium">{riskCase.primary_event.title}</span> - detected via{" "}
            {PILLAR_LABEL[riskCase.primary_event.source_pillar]} on {new Date(riskCase.primary_event.created_at).toLocaleString()}.
          </p>
        )}
      </section>

      {/* What is affected */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">What is affected</h2>
        <div className="flex flex-wrap gap-2">
          {riskCase.affected_suppliers.map((s) => (
            <Link key={`sup-${s.id}`} to={`/suppliers/${s.id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:border-blue-400 dark:border-slate-700 dark:text-slate-300">
              Supplier: {s.name}
            </Link>
          ))}
          {riskCase.affected_components.map((c) => (
            <Link key={`comp-${c.id}`} to={`/components/${c.id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:border-blue-400 dark:border-slate-700 dark:text-slate-300">
              Component: {c.sku}
            </Link>
          ))}
          {riskCase.affected_purchase_orders.map((po) => (
            <Link key={`po-${po.id}`} to={`/purchase-orders/${po.id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:border-blue-400 dark:border-slate-700 dark:text-slate-300">
              PO: {po.po_number}
            </Link>
          ))}
          {riskCase.affected_shipments.map((s) => (
            <Link key={`shp-${s.id}`} to={`/shipments/${s.id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:border-blue-400 dark:border-slate-700 dark:text-slate-300">
              Shipment: {s.shipment_number}
            </Link>
          ))}
          {riskCase.affected_production_orders.map((p) => (
            <Link key={`prod-${p.id}`} to={`/production-orders/${p.id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:border-blue-400 dark:border-slate-700 dark:text-slate-300">
              Production: {p.order_number}
            </Link>
          ))}
          {riskCase.affected_suppliers.length === 0 &&
            riskCase.affected_components.length === 0 &&
            riskCase.affected_purchase_orders.length === 0 &&
            riskCase.affected_shipments.length === 0 &&
            riskCase.affected_production_orders.length === 0 && (
              <p className="text-xs text-slate-400">No records matched yet.</p>
            )}
        </div>
      </section>

      {/* Inventory and production impact */}
      {riskCase.impacts.length > 0 && (
        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Inventory and production impact</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {riskCase.impacts.map((impact, i) => (
              <div key={i} className="col-span-2 grid grid-cols-2 gap-3 sm:col-span-4 sm:grid-cols-4">
                <Metric label="Available inventory" value={impact.quantity_available} />
                <Metric label="Runout date" value={impact.projected_runout_date ?? "None projected"} />
                <Metric label="Shortage qty" value={impact.shortage_quantity} accent={impact.shortage_quantity > 0} />
                <Metric label="Units at risk" value={impact.finished_units_at_risk} accent={impact.finished_units_at_risk > 0} />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Recommendations */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
          Recommendations ({riskCase.recommendations.length})
        </h2>
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {riskCase.recommendations.map((rec) => (
            <div
              key={rec.id}
              className="rounded-lg border border-slate-200 bg-white p-4 text-sm shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium capitalize text-slate-900 dark:text-slate-100">
                  {rec.action_type.replaceAll("_", " ")}
                </span>
                <StatusBadge status={rec.status} />
              </div>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">{rec.reason}</p>
              <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-500">
                <dt className="font-medium text-slate-600 dark:text-slate-400">Cost</dt>
                <dd>{rec.estimated_cost}</dd>
                <dt className="font-medium text-slate-600 dark:text-slate-400">Benefit</dt>
                <dd>{rec.estimated_benefit}</dd>
                <dt className="font-medium text-slate-600 dark:text-slate-400">Risks</dt>
                <dd>{rec.risks}</dd>
                <dt className="font-medium text-slate-600 dark:text-slate-400">Assumptions</dt>
                <dd>{rec.assumptions}</dd>
                <dt className="font-medium text-slate-600 dark:text-slate-400">Confidence</dt>
                <dd>{Math.round(rec.confidence * 100)}%</dd>
              </dl>
              {rec.simulated_financial_exposure !== null && (
                <div className="mt-3 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs dark:border-emerald-800 dark:bg-emerald-900/20">
                  <p className="font-medium uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                    If adopted
                  </p>
                  <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-emerald-800 dark:text-emerald-300">
                    <span className="text-slate-500 line-through dark:text-slate-500">
                      ${riskCase.financial_exposure.toLocaleString()}
                    </span>
                    <span aria-hidden="true">&rarr;</span>
                    <span className="font-semibold">${rec.simulated_financial_exposure.toLocaleString()}</span>
                    <span className="text-slate-500 dark:text-slate-400">exposure</span>
                    {rec.simulated_shortage_quantity !== null && (
                      <span className="text-slate-500 dark:text-slate-400">
                        &middot; {rec.simulated_shortage_quantity} units short (was{" "}
                        {riskCase.impacts.reduce((sum, i) => sum + i.shortage_quantity, 0)})
                      </span>
                    )}
                  </p>
                </div>
              )}
              {rec.status === "proposed" && (
                <div className="mt-3 flex gap-2">
                  <button
                    onClick={() => handleRecommendation(rec.id, "selected")}
                    disabled={savingRecommendationId === rec.id}
                    className="rounded-md border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-xs text-emerald-700 hover:bg-emerald-100 disabled:opacity-50 dark:border-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300"
                  >
                    Select
                  </button>
                  <button
                    onClick={() => handleRecommendation(rec.id, "dismissed")}
                    disabled={savingRecommendationId === rec.id}
                    className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    Dismiss
                  </button>
                </div>
              )}
            </div>
          ))}
          {riskCase.recommendations.length === 0 && <p className="text-xs text-slate-400">No recommendations generated.</p>}
        </div>
      </section>

      {/* Evidence + Copilot */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Evidence ({riskCase.evidence.length})
          </h2>
          <div className="h-[420px]">
            <AlertFeed events={riskCase.evidence} groupBy="severity" />
          </div>
        </div>
        <div className="lg:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Copilot</h2>
          <div className="h-[420px]">
            <AgentPanel caseNumber={riskCase.case_number} />
          </div>
        </div>
      </section>

      {/* Timeline */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
          Timeline ({riskCase.timeline.length})
        </h2>
        <Timeline entries={riskCase.timeline} />
      </section>
    </div>
  );
}

function Metric({ label, value, accent }: { label: string; value: string | number; accent?: boolean }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      <p className="text-[11px] uppercase tracking-wide text-slate-400 dark:text-slate-500">{label}</p>
      <p className={`mt-1 text-lg font-semibold ${accent ? "text-red-500 dark:text-red-400" : "text-slate-900 dark:text-slate-100"}`}>
        {value}
      </p>
    </div>
  );
}
