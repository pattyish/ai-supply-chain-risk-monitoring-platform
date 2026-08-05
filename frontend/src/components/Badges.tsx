import type { Severity } from "../types/events";

const SEVERITY_BADGE: Record<Severity, string> = {
  info: "bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300",
  warning: "bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300",
  critical: "bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span className={`rounded px-2 py-0.5 text-[11px] font-semibold uppercase ${SEVERITY_BADGE[severity]}`}>
      {severity}
    </span>
  );
}

const STATUS_BADGE: Record<string, string> = {
  new: "bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300",
  under_review: "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300",
  action_required: "bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300",
  awaiting_approval: "bg-purple-100 text-purple-700 dark:bg-purple-500/20 dark:text-purple-300",
  monitoring: "bg-slate-100 text-slate-600 dark:bg-slate-700/40 dark:text-slate-300",
  resolved: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300",
  dismissed: "bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500",
  open: "bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300",
  proposed: "bg-slate-100 text-slate-600 dark:bg-slate-700/40 dark:text-slate-300",
  selected: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300",
  at_risk: "bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300",
  on_track: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300",
};

export function StatusBadge({ status }: { status: string }) {
  const classes = STATUS_BADGE[status] ?? "bg-slate-100 text-slate-600 dark:bg-slate-700/40 dark:text-slate-300";
  return (
    <span className={`rounded px-2 py-0.5 text-[11px] font-medium capitalize ${classes}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}
