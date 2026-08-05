import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getShipments } from "../api/client";
import { DataTable } from "../components/DataTable";
import type { ShipmentSummary } from "../types/supplyChain";

const columns: ColumnDef<ShipmentSummary>[] = [
  { accessorKey: "shipment_number", header: "Shipment" },
  { accessorKey: "supplier_name", header: "Supplier" },
  { accessorKey: "transport_mode", header: "Mode" },
  { accessorKey: "expected_arrival", header: "Expected arrival" },
  { accessorKey: "predicted_arrival", header: "Predicted arrival" },
  {
    accessorKey: "delay_probability",
    header: "Delay probability",
    cell: ({ getValue }) => {
      const value = getValue<number>();
      return (
        <span className={value >= 0.5 ? "font-medium text-red-500 dark:text-red-400" : ""}>
          {Math.round(value * 100)}%
        </span>
      );
    },
  },
  { accessorKey: "current_milestone", header: "Current milestone" },
];

export function ShipmentsPage() {
  const navigate = useNavigate();
  const [shipments, setShipments] = useState<ShipmentSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getShipments()
      .then(setShipments)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Shipments</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        In-transit shipments with predicted arrival and delay probability.
      </p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable data={shipments} columns={columns} onRowClick={(row) => navigate(`/shipments/${row.id}`)} />
      )}
    </div>
  );
}
