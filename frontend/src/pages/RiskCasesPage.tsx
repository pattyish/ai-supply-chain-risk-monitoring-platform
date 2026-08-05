import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getCases } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { DataTable } from "../components/DataTable";
import type { CaseStatus, RiskCaseSummary } from "../types/cases";
import type { Severity } from "../types/events";

const STATUS_OPTIONS: (CaseStatus | "")[] = [
  "", "new", "under_review", "action_required", "awaiting_approval", "monitoring", "resolved", "dismissed",
];
const SEVERITY_OPTIONS: (Severity | "")[] = ["", "critical", "warning", "info"];

const columns: ColumnDef<RiskCaseSummary>[] = [
  { accessorKey: "case_number", header: "Case" },
  { accessorKey: "title", header: "Title" },
  {
    accessorKey: "severity",
    header: "Severity",
    cell: ({ getValue }) => <SeverityBadge severity={getValue<Severity>()} />,
  },
  {
    accessorKey: "status",
    header: "Status",
    cell: ({ getValue }) => <StatusBadge status={getValue<string>()} />,
  },
  {
    accessorKey: "owner",
    header: "Owner",
    cell: ({ getValue }) => getValue<RiskCaseSummary["owner"]>()?.name ?? "Unassigned",
  },
  { accessorKey: "due_date", header: "Due date", cell: ({ getValue }) => getValue<string | null>() ?? "-" },
  {
    accessorKey: "financial_exposure",
    header: "Financial exposure",
    cell: ({ getValue }) => `$${getValue<number>().toLocaleString()}`,
  },
  { accessorKey: "priority_score", header: "Priority" },
];

export function RiskCasesPage() {
  const navigate = useNavigate();
  const [cases, setCases] = useState<RiskCaseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<CaseStatus | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");

  useEffect(() => {
    setLoading(true);
    getCases({ status: status || undefined, severity: severity || undefined })
      .then(setCases)
      .finally(() => setLoading(false));
  }, [status, severity]);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Risk Cases</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Every disruption being actively managed, prioritized by urgency and business impact.
      </p>

      <div className="mb-4 flex flex-wrap gap-3">
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value as CaseStatus | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s === "" ? "All statuses" : s.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value as Severity | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          {SEVERITY_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s === "" ? "All severities" : s}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-slate-400">Loading...</p>
      ) : (
        <DataTable
          data={cases}
          columns={columns}
          onRowClick={(row) => navigate(`/cases/${row.id}`)}
          emptyMessage="No cases match these filters."
        />
      )}
    </div>
  );
}
