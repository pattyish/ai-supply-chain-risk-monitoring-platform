import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getPurchaseOrder } from "../api/client";
import { StatusBadge } from "../components/Badges";
import type { PurchaseOrderDetail } from "../types/supplyChain";

export function PurchaseOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [po, setPo] = useState<PurchaseOrderDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getPurchaseOrder(id)
      .then(setPo)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!po) return <p className="text-sm text-slate-400">Purchase order not found.</p>;

  return (
    <div>
      <div className="mb-6 rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{po.po_number}</h1>
          <StatusBadge status={po.status} />
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
          Supplier:{" "}
          <Link to={`/suppliers/${po.supplier_id}`} className="text-blue-600 hover:underline dark:text-blue-400">
            {po.supplier_name}
          </Link>{" "}
          - ordered {po.order_date} - required {po.required_date} - expected delivery {po.expected_delivery_date}
        </p>
      </div>

      <section className="mb-6">
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Lines ({po.lines.length})</h2>
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400 dark:border-slate-800 dark:text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Component</th>
                <th className="px-4 py-2.5">Ordered qty</th>
                <th className="px-4 py-2.5">Received qty</th>
                <th className="px-4 py-2.5">Outstanding qty</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {po.lines.map((line) => (
                <tr key={line.id}>
                  <td className="px-4 py-2.5">{line.component_sku}</td>
                  <td className="px-4 py-2.5">{line.ordered_qty}</td>
                  <td className="px-4 py-2.5">{line.received_qty}</td>
                  <td className="px-4 py-2.5">{line.outstanding_qty}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
          Linked shipments ({po.shipments.length})
        </h2>
        <ul className="space-y-2">
          {po.shipments.map((s) => (
            <li key={s.id}>
              <Link
                to={`/shipments/${s.id}`}
                className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
              >
                {s.shipment_number} - predicted arrival {s.predicted_arrival}
              </Link>
            </li>
          ))}
          {po.shipments.length === 0 && <p className="text-xs text-slate-400">No shipments linked yet.</p>}
        </ul>
      </section>
    </div>
  );
}
