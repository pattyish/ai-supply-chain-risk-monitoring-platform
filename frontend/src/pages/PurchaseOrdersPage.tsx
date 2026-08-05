import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getPurchaseOrders } from "../api/client";
import { StatusBadge } from "../components/Badges";
import { DataTable } from "../components/DataTable";
import type { PurchaseOrderSummary } from "../types/supplyChain";

const columns: ColumnDef<PurchaseOrderSummary>[] = [
  { accessorKey: "po_number", header: "PO number" },
  { accessorKey: "supplier_name", header: "Supplier" },
  { accessorKey: "order_date", header: "Order date" },
  { accessorKey: "required_date", header: "Required date" },
  { accessorKey: "expected_delivery_date", header: "Expected delivery" },
  {
    accessorKey: "status",
    header: "Status",
    cell: ({ getValue }) => <StatusBadge status={getValue<string>()} />,
  },
];

export function PurchaseOrdersPage() {
  const navigate = useNavigate();
  const [orders, setOrders] = useState<PurchaseOrderSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPurchaseOrders()
      .then(setOrders)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Purchase Orders</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Open and recent purchase orders, and which need supplier follow-up.
      </p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable data={orders} columns={columns} onRowClick={(row) => navigate(`/purchase-orders/${row.id}`)} />
      )}
    </div>
  );
}
