import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getEvents } from "../api/client";
import { AlertFeed } from "../components/AlertFeed";
import { useLiveData } from "../state/LiveDataContext";
import type { RiskEvent, SourcePillar } from "../types/events";

const PILLAR_META: Record<string, { label: string; description: string }> = {
  vision: {
    label: "Facility Monitoring",
    description: "Watches camera feeds at your monitored facilities and flags safety or congestion incidents as they happen.",
  },
  nlp: {
    label: "News Monitoring",
    description: "Scans real-time global news for events that could disrupt your suppliers - strikes, weather, disasters, unrest.",
  },
  forecasting: {
    label: "Delay Forecasting",
    description: "Predicts shipment delays and inventory shortfalls for your components before they become a problem.",
  },
};

const STATE_STYLES: Record<string, { dot: string; label: string }> = {
  online: { dot: "bg-emerald-400", label: "Online" },
  processing: { dot: "bg-amber-400 animate-pulse", label: "Processing" },
  offline: { dot: "bg-slate-400 dark:bg-slate-600", label: "Offline" },
};

const HISTORY_LIMIT = 100;

export function PillarDetailPage() {
  const { name } = useParams<{ name: string }>();
  const { pillars, subscribeToEvents } = useLiveData();
  const [events, setEvents] = useState<RiskEvent[]>([]);
  const [loading, setLoading] = useState(true);

  const meta = name ? PILLAR_META[name] : undefined;
  const status = pillars.find((p) => p.name === name);
  const style = STATE_STYLES[status?.state ?? "offline"];

  useEffect(() => {
    if (!name || !meta) return;
    let cancelled = false;
    setLoading(true);

    getEvents({ source_pillar: name as SourcePillar, limit: HISTORY_LIMIT })
      .then((fetched) => {
        if (!cancelled) setEvents(fetched);
      })
      .finally(() => !cancelled && setLoading(false));

    const unsubscribe = subscribeToEvents((event) => {
      if (event.source_pillar === name) {
        setEvents((prev) => [event, ...prev.filter((e) => e.id !== event.id)].slice(0, HISTORY_LIMIT));
      }
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [name, meta, subscribeToEvents]);

  if (!meta) {
    return <p className="text-sm text-slate-400 dark:text-slate-400">Unknown pillar.</p>;
  }

  return (
    <div>
      <div className="mb-6 flex items-start justify-between rounded-lg border border-slate-200 bg-white px-5 py-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
        <div>
          <div className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${style.dot}`} />
            <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{meta.label}</h1>
            <span className="text-xs text-slate-400 dark:text-slate-500">{style.label}</span>
          </div>
          <p className="mt-1 max-w-2xl text-xs text-slate-500 dark:text-slate-500">{meta.description}</p>
          {status?.detail && <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-600">{status.detail}</p>}
        </div>
      </div>

      <h2 className="mb-2 text-sm font-semibold text-slate-600 dark:text-slate-300">
        {meta.label} events {!loading && `(${events.length})`}
      </h2>
      <div className="h-[640px]">
        <AlertFeed events={events} groupBy="severity" />
      </div>
    </div>
  );
}
