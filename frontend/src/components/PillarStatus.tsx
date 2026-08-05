import { Link } from "react-router-dom";
import type { PillarStatus as PillarStatusType } from "../types/events";

// Business-facing names - a buyer evaluating this platform shouldn't need to
// know what "vision", "NLP", or "forecasting" mean as ML techniques. Each one
// names the business capability it delivers instead.
const PILLAR_LABELS: Record<PillarStatusType["name"], string> = {
  vision: "Facility Monitoring",
  nlp: "News Monitoring",
  forecasting: "Delay Forecasting",
  data_infra: "Data Infra",
  agent: "Copilot",
};

const PILLAR_DESCRIPTIONS: Record<PillarStatusType["name"], string> = {
  vision: "Watches your facilities for safety and congestion risks",
  nlp: "Scans global news for events that could disrupt your suppliers",
  forecasting: "Predicts shipment delays and inventory shortfalls",
  data_infra: "Internal data pipeline",
  agent: "Answers questions and recommends actions from your data",
};

// Data Infra (event bus/DB) is internal plumbing, not a customer-facing
// capability - the dashboard only surfaces the 4 AI pillars a customer
// actually cares about. It's still tracked and available via /metrics/pillars
// for debugging even though it isn't rendered here.
const DASHBOARD_PILLARS: { name: PillarStatusType["name"]; to: string }[] = [
  { name: "vision", to: "/pillars/vision" },
  { name: "nlp", to: "/pillars/nlp" },
  { name: "forecasting", to: "/pillars/forecasting" },
  { name: "agent", to: "/agent" },
];

const STATE_STYLES: Record<PillarStatusType["state"], { dot: string; label: string }> = {
  online: { dot: "bg-emerald-400", label: "Online" },
  processing: { dot: "bg-amber-400 animate-pulse", label: "Processing" },
  offline: { dot: "bg-slate-400 dark:bg-slate-600", label: "Offline" },
};

export function PillarStatusStrip({ statuses }: { statuses: PillarStatusType[] }) {
  const byName = new Map(statuses.map((s) => [s.name, s]));

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {DASHBOARD_PILLARS.map(({ name, to }) => {
        const status = byName.get(name);
        const state = status?.state ?? "offline";
        const style = STATE_STYLES[state];
        return (
          <Link
            key={name}
            to={to}
            className="flex flex-col gap-1 rounded-lg border border-slate-200 bg-white px-3 py-3 shadow-sm transition-all hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none dark:hover:border-slate-600 dark:hover:bg-slate-900"
          >
            <div className="flex items-center gap-2">
              <span className={`h-2 w-2 rounded-full ${style.dot}`} />
              <span className="text-sm font-medium text-slate-800 dark:text-slate-200">{PILLAR_LABELS[name]}</span>
            </div>
            <span className="text-xs text-slate-400 dark:text-slate-500">{style.label}</span>
            <p className="text-[11px] leading-snug text-slate-500 dark:text-slate-400">{PILLAR_DESCRIPTIONS[name]}</p>
            {status?.detail && (
              <span className="truncate text-[11px] text-slate-400 dark:text-slate-600" title={status.detail}>
                {status.detail}
              </span>
            )}
          </Link>
        );
      })}
    </div>
  );
}
