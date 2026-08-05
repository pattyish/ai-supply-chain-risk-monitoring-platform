import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getComponents } from "../api/client";
import { DataTable } from "../components/DataTable";
import type { ComponentSummary } from "../types/supplyChain";

const columns: ColumnDef<ComponentSummary>[] = [
  { accessorKey: "sku", header: "SKU" },
  { accessorKey: "name", header: "Component" },
  {
    accessorKey: "criticality",
    header: "Criticality",
    cell: ({ getValue }) => <span className="capitalize">{getValue<string>()}</span>,
  },
  { accessorKey: "primary_supplier_name", header: "Primary supplier" },
  { accessorKey: "safety_stock", header: "Safety stock" },
  {
    accessorKey: "unit_value",
    header: "Unit value",
    cell: ({ getValue }) => `$${getValue<number>().toLocaleString()}`,
  },
];

export function ComponentsPage() {
  const navigate = useNavigate();
  const [components, setComponents] = useState<ComponentSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getComponents()
      .then(setComponents)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Components</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Every SKU tracked in the connected data model, with its primary supplier and criticality.
      </p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable data={components} columns={columns} onRowClick={(row) => navigate(`/components/${row.id}`)} />
      )}
    </div>
  );
}
