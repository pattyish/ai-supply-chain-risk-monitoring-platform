import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getShipment } from "../api/client";
import type { ShipmentDetail } from "../types/supplyChain";

export function ShipmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [shipment, setShipment] = useState<ShipmentDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getShipment(id)
      .then(setShipment)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="text-sm text-slate-400">Loading...</p>;
  if (!shipment) return <p className="text-sm text-slate-400">Shipment not found.</p>;

  const delayed = shipment.predicted_arrival > shipment.expected_arrival;

  return (
    <div>
      <div className="mb-6 rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{shipment.shipment_number}</h1>
          <span className="text-xs text-slate-400">{shipment.transport_mode}</span>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">
          Supplier:{" "}
          <Link to={`/suppliers/${shipment.supplier_id}`} className="text-blue-600 hover:underline dark:text-blue-400">
            {shipment.supplier_name}
          </Link>{" "}
          - {shipment.origin} to {shipment.destination} - carrier {shipment.carrier}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-500">{shipment.current_milestone}</p>
      </div>

      <section className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Metric label="Expected arrival" value={shipment.expected_arrival} />
        <Metric label="Predicted arrival" value={shipment.predicted_arrival} accent={delayed} />
        <Metric label="Delay probability" value={`${Math.round(shipment.delay_probability * 100)}%`} accent={shipment.delay_probability >= 0.5} />
        <Metric
          label="Predicted delay range"
          value={`${shipment.predicted_delay_days_min}-${shipment.predicted_delay_days_max}d`}
        />
      </section>
      {delayed && (
        <p className="mb-6 text-xs text-slate-500 dark:text-slate-500">
          Predicted arrival has moved later than the originally expected date - see the linked purchase order and
          component pages for the downstream inventory/production impact.
        </p>
      )}

      <section className="mb-6">
        <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
          Contents ({shipment.lines.length})
        </h2>
        <ul className="space-y-2">
          {shipment.lines.map((line) => (
            <li key={line.id} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-800 dark:bg-slate-900/60">
              {line.component_sku} x {line.quantity}
            </li>
          ))}
        </ul>
      </section>

      {shipment.po && (
        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Purchase order</h2>
          <Link
            to={`/purchase-orders/${shipment.po.id}`}
            className="block rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:border-blue-400 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-blue-500"
          >
            {shipment.po.po_number}
          </Link>
        </section>
      )}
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
