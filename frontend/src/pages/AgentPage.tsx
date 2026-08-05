import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getCases } from "../api/client";
import { AgentPanel } from "../components/AgentPanel";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { useLiveData } from "../state/LiveDataContext";
import type { RiskCaseSummary } from "../types/cases";

const STATE_STYLES: Record<string, { dot: string; label: string }> = {
  online: { dot: "bg-emerald-400", label: "Online" },
  processing: { dot: "bg-amber-400 animate-pulse", label: "Processing" },
  offline: { dot: "bg-slate-400 dark:bg-slate-600", label: "Offline" },
};

const CASE_LIMIT = 10;

export function AgentPage() {
  const { pillars } = useLiveData();
  const [cases, setCases] = useState<RiskCaseSummary[]>([]);

  const status = pillars.find((p) => p.name === "agent");
  const style = STATE_STYLES[status?.state ?? "offline"];

  useEffect(() => {
    getCases().then((fetched) => {
      const open = fetched.filter((c) => c.status !== "resolved" && c.status !== "dismissed");
      setCases(open.slice(0, CASE_LIMIT));
    });
  }, []);

  return (
    <div>
      <div className="mb-6 flex items-start justify-between rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div>
          <div className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${style.dot}`} />
            <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Copilot</h1>
            <span className="text-xs text-slate-400 dark:text-slate-500">{style.label}</span>
          </div>
          <p className="mt-1 max-w-2xl text-xs text-slate-500 dark:text-slate-500">
            Evidence-grounded investigation assistant over the connected data model, risk cases, and forecasts.
            Ask a question here, or open a specific case for a scoped conversation.
          </p>
        </div>
      </div>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Ask the Copilot</h2>
          <div className="h-[640px]">
            <AgentPanel />
          </div>
        </div>
        <div className="lg:col-span-2">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-600 dark:text-slate-300">Open Risk Cases ({cases.length})</h2>
            <Link to="/cases" className="text-xs text-blue-600 hover:underline dark:text-blue-400">
              View all
            </Link>
          </div>
          <div className="h-[640px] overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
            {cases.length === 0 ? (
              <p className="flex h-full items-center justify-center px-4 text-center text-sm text-slate-400 dark:text-slate-500">
                No open risk cases.
              </p>
            ) : (
              <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                {cases.map((c) => (
                  <li key={c.id}>
                    <Link
                      to={`/cases/${c.id}`}
                      className="block px-4 py-3 text-sm hover:bg-slate-50 dark:hover:bg-slate-800/60"
                    >
                      <div className="flex items-center gap-2">
                        <SeverityBadge severity={c.severity} />
                        <span className="truncate font-medium text-slate-800 dark:text-slate-200">{c.title}</span>
                      </div>
                      <div className="mt-1 flex items-center gap-3 text-xs text-slate-400">
                        <StatusBadge status={c.status} />
                        <span>${c.financial_exposure.toLocaleString()} exposure</span>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
