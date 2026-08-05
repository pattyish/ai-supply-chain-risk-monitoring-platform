import type { ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { getUsers } from "../api/client";
import { DataTable } from "../components/DataTable";
import type { UserSummary } from "../types/cases";

const columns: ColumnDef<UserSummary>[] = [
  { accessorKey: "name", header: "Name" },
  { accessorKey: "email", header: "Email" },
  {
    accessorKey: "role",
    header: "Role",
    cell: ({ getValue }) => <span className="capitalize">{getValue<string>().replaceAll("_", " ")}</span>,
  },
];

export function UsersPage() {
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getUsers()
      .then(setUsers)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-1 text-lg font-semibold text-slate-900 dark:text-slate-100">Administration - Users</h1>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-500">
        Every seeded demo account and its role. Used for case ownership assignment.
      </p>
      {loading ? <p className="text-sm text-slate-400">Loading...</p> : <DataTable data={users} columns={columns} />}
    </div>
  );
}
