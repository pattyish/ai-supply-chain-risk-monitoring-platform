import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getCases, getInventory, getProductionOrders } from "../api/client";
import { AgentPanel } from "../components/AgentPanel";
import { AlertFeed } from "../components/AlertFeed";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";
import { PillarStatusStrip } from "../components/PillarStatus";
import { useLiveData } from "../state/LiveDataContext";
import type { RiskCaseSummary } from "../types/cases";

export function Overview() {
  const { metrics, pillars, events } = useLiveData();
  const [topCases, setTopCases] = useState<RiskCaseSummary[]>([]);
  const [totalExposure, setTotalExposure] = useState(0);
  const [productionOrdersAtRisk, setProductionOrdersAtRisk] = useState(0);
  const [componentsRunningOut, setComponentsRunningOut] = useState(0);

  useEffect(() => {
    getCases().then((cases) => {
      const open = cases.filter((c) => c.status !== "resolved" && c.status !== "dismissed");
      setTopCases(open.slice(0, 5));
      setTotalExposure(open.reduce((sum, c) => sum + c.financial_exposure, 0));
    });
    getProductionOrders().then((orders) => {
      setProductionOrdersAtRisk(orders.filter((o) => o.risk_status === "at_risk").length);
    });
    getInventory().then((items) => {
      setComponentsRunningOut(items.filter((i) => i.projected_runout_date !== null).length);
    });
  }, []);

  return (
    <div>
      <section className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <MetricCard
          label="Unified Risk Score"
          value={metrics ? metrics.risk_score.toFixed(0) : "-"}
          accent={metrics && metrics.risk_score >= 70 ? "critical" : metrics && metrics.risk_score >= 40 ? "warning" : "default"}
          subtext={`last ${metrics?.lookback_hours ?? 72}h`}
        />
        <MetricCard
          label="Total Financial Exposure"
          value={`$${totalExposure.toLocaleString()}`}
          accent={totalExposure > 0 ? "critical" : "default"}
          subtext="across open risk cases"
        />
        <MetricCard
          label="Production Orders at Risk"
          value={productionOrdersAtRisk}
          accent={productionOrdersAtRisk > 0 ? "warning" : "default"}
        />
        <MetricCard
          label="Components Projected to Run Out"
          value={componentsRunningOut}
          accent={componentsRunningOut > 0 ? "warning" : "default"}
        />
      </section>

      <section className="mb-6">
        <PillarStatusStrip statuses={pillars} />
      </section>

      <section className="mb-6">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-600 dark:text-slate-300">Top Risk Cases</h2>
          <Link to="/cases" className="text-xs text-blue-600 hover:underline dark:text-blue-400">
            View all cases
          </Link>
        </div>
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
          {topCases.length === 0 ? (
            <p className="px-4 py-6 text-center text-sm text-slate-400">No open risk cases.</p>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {topCases.map((c) => (
                <li key={c.id}>
                  <Link
                    to={`/cases/${c.id}`}
                    className="flex items-center justify-between gap-3 px-4 py-3 text-sm hover:bg-slate-50 dark:hover:bg-slate-800/60"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <SeverityBadge severity={c.severity} />
                      <span className="truncate font-medium text-slate-800 dark:text-slate-200">{c.title}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-3 text-xs text-slate-400">
                      <StatusBadge status={c.status} />
                      <span>${c.financial_exposure.toLocaleString()}</span>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Live Alert Feed</h2>
          <div className="h-[560px]">
            <AlertFeed events={events} groupBy="pillar" />
          </div>
        </div>
        <div className="lg:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">Copilot</h2>
          <div className="h-[560px]">
            <AgentPanel />
          </div>
        </div>
      </section>
    </div>
  );
}
