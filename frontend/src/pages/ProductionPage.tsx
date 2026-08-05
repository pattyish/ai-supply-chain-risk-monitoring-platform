import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getProductionOrders } from "../api/client";
import { StatusBadge } from "../components/Badges";
import { DataTable } from "../components/DataTable";
import type { ProductionOrderSummary } from "../types/supplyChain";

const columns: ColumnDef<ProductionOrderSummary>[] = [
  { accessorKey: "order_number", header: "Order" },
  { accessorKey: "finished_product", header: "Finished product" },
  { accessorKey: "facility_name", header: "Facility" },
  { accessorKey: "planned_qty", header: "Planned qty" },
  { accessorKey: "planned_start_date", header: "Planned start" },
  {
    accessorKey: "revenue_at_risk",
    header: "Revenue at risk",
    cell: ({ getValue }) => `$${getValue<number>().toLocaleString()}`,
  },
  {
    accessorKey: "risk_status",
    header: "Status",
    cell: ({ getValue }) => <StatusBadge status={getValue<string>()} />,
  },
];

export function ProductionPage() {
  const navigate = useNavigate();
  const [orders, setOrders] = useState<ProductionOrderSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getProductionOrders()
      .then(setOrders)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Production</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Production orders and which are at risk because of a component shortage.
      </p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable data={orders} columns={columns} onRowClick={(row) => navigate(`/production-orders/${row.id}`)} />
      )}
    </div>
  );
}
