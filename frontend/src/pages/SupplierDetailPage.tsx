import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getSupplier } from "../api/client";
import type { SupplierDetail } from "../types/supplyChain";

export function SupplierDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [supplier, setSupplier] = useState<SupplierDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getSupplier(id)
      .then(setSupplier)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!supplier) return <p className="text-sm text-slate-400">Supplier not found.</p>;

  return (
    <div>
      <div className="mb-6 rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{supplier.name}</h1>
          <span className="text-xs text-slate-400">{supplier.code}</span>
          {supplier.single_source && (
            <span className="rounded bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-700 dark:bg-red-500/20 dark:text-red-300">
              Single-source
            </span>
          )}
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
          {supplier.country} - risk level: <span className="capitalize">{supplier.risk_level}</span> - criticality:{" "}
          <span className="capitalize">{supplier.criticality}</span>
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Facilities ({supplier.facilities.length})
          </h2>
          <ul className="space-y-2">
            {supplier.facilities.map((f) => (
              <li key={f.id} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-900/60">
                {f.name} <span className="text-xs text-slate-400">- {f.location}</span>
              </li>
            ))}
            {supplier.facilities.length === 0 && <p className="text-xs text-slate-400">No facilities on file.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Components supplied ({supplier.components_supplied.length})
          </h2>
          <ul className="space-y-2">
            {supplier.components_supplied.map((c) => (
              <li key={c.id}>
                <Link
                  to={`/components/${c.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {c.sku} <span className="text-xs text-slate-400">- {c.name}</span>
                </Link>
              </li>
            ))}
            {supplier.components_supplied.length === 0 && <p className="text-xs text-slate-400">None on file.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Open purchase orders ({supplier.open_purchase_orders.length})
          </h2>
          <ul className="space-y-2">
            {supplier.open_purchase_orders.map((po) => (
              <li key={po.id}>
                <Link
                  to={`/purchase-orders/${po.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {po.po_number} <span className="text-xs text-slate-400">- required {po.required_date}</span>
                </Link>
              </li>
            ))}
            {supplier.open_purchase_orders.length === 0 && <p className="text-xs text-slate-400">None open.</p>}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
            Active shipments ({supplier.active_shipments.length})
          </h2>
          <ul className="space-y-2">
            {supplier.active_shipments.map((s) => (
              <li key={s.id}>
                <Link
                  to={`/shipments/${s.id}`}
                  className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
                >
                  {s.shipment_number}{" "}
                  <span className="text-xs text-slate-400">- predicted arrival {s.predicted_arrival}</span>
                </Link>
              </li>
            ))}
            {supplier.active_shipments.length === 0 && <p className="text-xs text-slate-400">None active.</p>}
          </ul>
        </section>

        {supplier.alternate_suppliers.length > 0 && (
          <section className="lg:col-span-2">
            <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Alternate suppliers on file</h2>
            <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {supplier.alternate_suppliers.map((alt) => (
                <li key={alt.name} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-900/60">
                  {alt.name}{" "}
                  <span className="text-xs text-slate-400">
                    - {alt.lead_time_days}d lead time, {alt.relative_cost} cost
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
