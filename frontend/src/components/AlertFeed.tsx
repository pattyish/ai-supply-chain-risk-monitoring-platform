import { useMemo, useState } from "react";
import type { RiskEvent, Severity, SourcePillar } from "../types/events";

const SEVERITY_STYLES: Record<Severity, string> = {
  info: "border-l-blue-500 bg-blue-500/5",
  warning: "border-l-amber-500 bg-amber-500/[0.06]",
  critical: "border-l-red-500 bg-red-500/[0.06]",
};

const SEVERITY_BADGE: Record<Severity, string> = {
  info: "bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300",
  warning: "bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300",
  critical: "bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300",
};

const PILLAR_BADGE: Record<SourcePillar, string> = {
  vision: "bg-purple-100 text-purple-700 dark:bg-purple-500/20 dark:text-purple-300",
  nlp: "bg-teal-100 text-teal-700 dark:bg-teal-500/20 dark:text-teal-300",
  forecasting: "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300",
  agent: "bg-pink-100 text-pink-700 dark:bg-pink-500/20 dark:text-pink-300",
};

// Business-facing labels for each detection source, so an alert row reads as
// "Facility Monitoring" rather than the internal pillar key "vision".
export const PILLAR_LABEL: Record<SourcePillar, string> = {
  vision: "Facility Monitoring",
  nlp: "News Monitoring",
  forecasting: "Delay Forecasting",
  agent: "Copilot",
};

function formatTime(iso: string): string {
  const date = new Date(iso);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// Fixed display order regardless of which pillars happen to be present in
// the current event list.
const PILLAR_TAB_ORDER: SourcePillar[] = ["vision", "forecasting", "nlp", "agent"];
const SEVERITY_TAB_ORDER: Severity[] = ["critical", "warning", "info"];
const SEVERITY_TAB_LABEL: Record<Severity, string> = { critical: "Critical", warning: "Warning", info: "Info" };

type GroupBy = "pillar" | "severity";
type TabDef = { key: string; label: string; count: number };

export function AlertFeed({ events, groupBy }: { events: RiskEvent[]; groupBy?: GroupBy }) {
  const [activeTab, setActiveTab] = useState("all");

  const tabs: TabDef[] = useMemo(() => {
    if (groupBy === "pillar") {
      return [
        { key: "all", label: "All", count: events.length },
        ...PILLAR_TAB_ORDER.filter((p) => events.some((e) => e.source_pillar === p)).map((p) => ({
          key: p,
          label: PILLAR_LABEL[p],
          count: events.filter((e) => e.source_pillar === p).length,
        })),
      ];
    }
    if (groupBy === "severity") {
      return [
        { key: "all", label: "All", count: events.length },
        ...SEVERITY_TAB_ORDER.filter((s) => events.some((e) => e.severity === s)).map((s) => ({
          key: s,
          label: SEVERITY_TAB_LABEL[s],
          count: events.filter((e) => e.severity === s).length,
        })),
      ];
    }
    return [];
  }, [events, groupBy]);

  const visibleEvents = useMemo(() => {
    if (!groupBy || activeTab === "all") return events;
    return groupBy === "pillar"
      ? events.filter((e) => e.source_pillar === activeTab)
      : events.filter((e) => e.severity === activeTab);
  }, [events, groupBy, activeTab]);

  if (events.length === 0) {
    return (
      <div className="flex h-full items-center justify-center rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-400 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-500">
        No events yet - waiting for live signal...
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      {tabs.length > 1 && (
        <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-slate-200 px-2 pt-2 dark:border-slate-800">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`shrink-0 whitespace-nowrap rounded-t-md px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === tab.key
                  ? "border-b-2 border-blue-500 text-blue-600 dark:border-blue-400 dark:text-blue-400"
                  : "border-b-2 border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {tab.label} <span className="text-slate-400 dark:text-slate-500">({tab.count})</span>
            </button>
          ))}
        </div>
      )}
      <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-3">
        {visibleEvents.length === 0 ? (
          <p className="flex h-full items-center justify-center text-sm text-slate-400 dark:text-slate-500">
            No events in this category.
          </p>
        ) : (
          visibleEvents.map((event) => (
            <div
              key={event.id}
              className={`rounded-md border-l-4 px-4 py-3 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40 ${SEVERITY_STYLES[event.severity]}`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-[11px] font-semibold uppercase ${SEVERITY_BADGE[event.severity]}`}>
                    {event.severity}
                  </span>
                  <span className={`rounded px-2 py-0.5 text-[11px] font-medium ${PILLAR_BADGE[event.source_pillar]}`}>
                    {PILLAR_LABEL[event.source_pillar]}
                  </span>
                  <span className="text-xs text-slate-400 dark:text-slate-500">
                    {event.entity_type}:{event.entity_id}
                  </span>
                </div>
                <span className="shrink-0 text-[11px] text-slate-400 dark:text-slate-500">{formatTime(event.created_at)}</span>
              </div>
              <p className="mt-1 text-sm font-medium text-slate-900 dark:text-slate-100">{event.title}</p>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{event.description}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
