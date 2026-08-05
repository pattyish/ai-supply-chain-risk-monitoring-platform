import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getComponent } from "../api/client";
import type { ComponentDetail } from "../types/supplyChain";

export function ComponentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [component, setComponent] = useState<ComponentDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getComponent(id)
      .then(setComponent)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!component) return <p className="text-sm text-slate-400">Component not found.</p>;

  const impact = component.impact;
  const supplyOk = !impact || impact.shortage_quantity === 0;

  return (
    <div>
      <div className="mb-6 rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{component.name}</h1>
          <span className="text-xs text-slate-400">{component.sku}</span>
          <span
            className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
              supplyOk
                ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300"
                : "bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300"
            }`}
          >
            {supplyOk ? "Supply sufficient for planned production" : "Supply insufficient - shortage projected"}
          </span>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
          Criticality: <span className="capitalize">{component.criticality}</span> - safety stock:{" "}
          {component.safety_stock} - primary supplier:{" "}
          {component.primary_supplier_id ? (
            <Link to={`/suppliers/${component.primary_supplier_id}`} className="text-blue-600 hover:underline dark:text-blue-400">
              {component.primary_supplier_name}
            </Link>
          ) : (
            "none on file"
          )}
        </p>
      </div>

      {impact && (
        <section className="mb-6">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Business impact</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Metric label="Available now" value={impact.quantity_available} />
            <Metric label="Incoming qty" value={impact.incoming_qty} />
            <Metric label="Projected runout" value={impact.projected_runout_date ?? "None projected"} />
            <Metric label="Shortage qty" value={impact.shortage_quantity} accent={impact.shortage_quantity > 0} />
            <Metric label="Finished units at risk" value={impact.finished_units_at_risk} accent={impact.finished_units_at_risk > 0} />
            <Metric
              label="Financial exposure"
              value={`$${impact.financial_exposure.toLocaleString()}`}
              accent={impact.financial_exposure > 0}
            />
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Inventory ({component.inventory.length})
          </h2>
          <ul className="space-y-2">
            {component.inventory.map((inv) => (
              <li key={inv.id} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-900/60">
                {inv.facility_name}: {inv.quantity_available} available ({inv.quantity_on_hand} on hand, {inv.quantity_allocated} allocated)
              </li>
            ))}
            {component.inventory.length === 0 && <p className="text-xs text-slate-400">No inventory on file.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Related production orders ({component.related_production_orders.length})
          </h2>
          <ul className="space-y-2">
            {component.related_production_orders.map((p) => (
              <li key={p.id}>
                <Link
                  to={`/production-orders/${p.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {p.order_number} - {p.finished_product}{" "}
                  <span className={p.risk_status === "at_risk" ? "text-red-500" : "text-emerald-500"}>({p.risk_status})</span>
                </Link>
              </li>
            ))}
            {component.related_production_orders.length === 0 && <p className="text-xs text-slate-400">None on file.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Open purchase orders ({component.open_purchase_orders.length})
          </h2>
          <ul className="space-y-2">
            {component.open_purchase_orders.map((po) => (
              <li key={po.id}>
                <Link
                  to={`/purchase-orders/${po.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {po.po_number}
                </Link>
              </li>
            ))}
            {component.open_purchase_orders.length === 0 && <p className="text-xs text-slate-400">None open.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Active shipments ({component.active_shipments.length})
          </h2>
          <ul className="space-y-2">
            {component.active_shipments.map((s) => (
              <li key={s.id}>
                <Link
                  to={`/shipments/${s.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {s.shipment_number} - predicted {s.predicted_arrival}
                </Link>
              </li>
            ))}
            {component.active_shipments.length === 0 && <p className="text-xs text-slate-400">None active.</p>}
          </ul>
        </section>
      </div>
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
