import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getProductionOrder } from "../api/client";
import { StatusBadge } from "../components/Badges";
import type { ProductionOrderDetail } from "../types/supplyChain";

export function ProductionOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [order, setOrder] = useState<ProductionOrderDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getProductionOrder(id)
      .then(setOrder)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!order) return <p className="text-sm text-slate-400">Production order not found.</p>;

  return (
    <div>
      <div className="mb-6 rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{order.order_number}</h1>
          <StatusBadge status={order.risk_status} />
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
          {order.finished_product} at {order.facility_name} - planned {order.planned_qty} units, {order.planned_start_date}{" "}
          to {order.planned_completion_date}
        </p>
        {order.customer_order_ref && (
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
            Customer order: {order.customer_order_ref} - revenue at risk: ${order.revenue_at_risk.toLocaleString()}
          </p>
        )}
      </div>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Required components</h2>
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800 dark:text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Component</th>
                <th className="px-4 py-2.5">Required</th>
                <th className="px-4 py-2.5">Available</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {order.components.map((c) => {
                const short = c.qty_available !== null && c.qty_available < c.qty_required;
                return (
                  <tr key={c.component_id}>
                    <td className="px-4 py-2.5">
                      {c.component_sku} - {c.component_name}
                    </td>
                    <td className="px-4 py-2.5">{c.qty_required}</td>
                    <td className="px-4 py-2.5">{c.qty_available ?? "-"}</td>
                    <td className="px-4 py-2.5">
                      {short ? (
                        <span className="text-red-500 dark:text-red-400">Missing/delayed</span>
                      ) : (
                        <span className="text-emerald-600 dark:text-emerald-400">Sufficient</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
