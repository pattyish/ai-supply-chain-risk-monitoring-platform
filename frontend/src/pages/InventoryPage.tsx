import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { getInventory } from "../api/client";
import { DataTable } from "../components/DataTable";
import type { InventoryItemOut } from "../types/supplyChain";

const STALE_HOURS = 24;

function isStale(updatedAt: string): boolean {
  return Date.now() - new Date(updatedAt).getTime() > STALE_HOURS * 60 * 60 * 1000;
}

const columns: ColumnDef<InventoryItemOut>[] = [
  { accessorKey: "component_sku", header: "Component" },
  { accessorKey: "facility_name", header: "Facility" },
  { accessorKey: "quantity_on_hand", header: "On hand" },
  { accessorKey: "quantity_allocated", header: "Allocated" },
  {
    accessorKey: "quantity_available",
    header: "Available",
    cell: ({ row }) => {
      const item = row.original;
      const low = item.quantity_available < item.safety_stock;
      return <span className={low ? "font-medium text-red-500 dark:text-red-400" : ""}>{item.quantity_available}</span>;
    },
  },
  { accessorKey: "safety_stock", header: "Safety stock" },
  { accessorKey: "incoming_qty", header: "Incoming qty" },
  { accessorKey: "incoming_predicted_date", header: "Predicted arrival" },
  {
    accessorKey: "projected_runout_date",
    header: "Projected runout",
    cell: ({ getValue }) => getValue<string | null>() ?? "-",
  },
  {
    id: "freshness",
    header: "Data freshness",
    accessorFn: (row) => row.updated_at,
    cell: ({ row }) =>
      isStale(row.original.updated_at) ? (
        <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:bg-amber-500/20 dark:text-amber-300">
          Stale
        </span>
      ) : (
        <span className="text-xs text-slate-400">Current</span>
      ),
  },
];

export function InventoryPage() {
  const [items, setItems] = useState<InventoryItemOut[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getInventory()
      .then(setItems)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Inventory</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Current stock per component/facility, with incoming quantities and projected runout.
      </p>
      {loading ? <p className="text-sm text-slate-400">Loading...</p> : <DataTable data={items} columns={columns} />}
    </div>
  );
}
