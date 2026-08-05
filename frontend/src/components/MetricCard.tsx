interface MetricCardProps {
  label: string;
  value: string | number;
  accent?: "default" | "warning" | "critical";
  subtext?: string;
}

const accentClasses: Record<NonNullable<MetricCardProps["accent"]>, string> = {
  default: "text-slate-900 dark:text-slate-100",
  warning: "text-amber-500 dark:text-amber-400",
  critical: "text-red-500 dark:text-red-400",
};

export function MetricCard({ label, value, accent = "default", subtext }: MetricCardProps) {
  return (
    <div className="group flex flex-col gap-1 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      <span className="text-xs font-medium uppercase tracking-wide text-slate-400 dark:text-slate-500">{label}</span>
      <span className={`text-3xl font-semibold tabular-nums ${accentClasses[accent]}`}>{value}</span>
      {subtext && <span className="text-xs text-slate-400 dark:text-slate-500">{subtext}</span>}
    </div>
  );
}
