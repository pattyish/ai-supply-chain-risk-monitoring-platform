import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getSuppliers } from "../api/client";
import { DataTable } from "../components/DataTable";
import type { SupplierSummary } from "../types/supplyChain";

const columns: ColumnDef<SupplierSummary>[] = [
  { accessorKey: "code", header: "Code" },
  { accessorKey: "name", header: "Supplier" },
  { accessorKey: "country", header: "Country" },
  {
    accessorKey: "risk_level",
    header: "Risk level",
    cell: ({ getValue }) => <span className="capitalize">{getValue<string>()}</span>,
  },
  {
    accessorKey: "criticality",
    header: "Criticality",
    cell: ({ getValue }) => <span className="capitalize">{getValue<string>()}</span>,
  },
  {
    accessorKey: "single_source",
    header: "Single-source",
    cell: ({ getValue }) => (getValue<boolean>() ? "Yes" : "No"),
  },
];

export function SuppliersPage() {
  const navigate = useNavigate();
  const [suppliers, setSuppliers] = useState<SupplierSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getSuppliers()
      .then(setSuppliers)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Suppliers</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Every supplier feeding a purchase order or component in the connected data model.
      </p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable data={suppliers} columns={columns} onRowClick={(row) => navigate(`/suppliers/${row.id}`)} />
      )}
    </div>
  );
}
