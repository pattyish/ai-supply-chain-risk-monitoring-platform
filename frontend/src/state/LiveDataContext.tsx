import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { connectLiveSocket, getEvents, getMe, getMetrics, getPillarStatuses } from "../api/client";
import type { UserSummary } from "../types/cases";
import type { Metrics, PillarStatus, RiskEvent } from "../types/events";

const MAX_FEED_EVENTS = 60;
const POLL_INTERVAL_MS = 10_000;

type EventListener = (event: RiskEvent) => void;

interface LiveDataValue {
  metrics: Metrics | null;
  pillars: PillarStatus[];
  events: RiskEvent[];
  live: boolean;
  currentUser: UserSummary | null;
  /** Subscribe to every incoming live risk event (not just the capped combined
   * list) - pillar-specific pages use this to prepend live matches onto their
   * own independently-fetched, filtered history. Returns an unsubscribe fn. */
  subscribeToEvents: (listener: EventListener) => () => void;
}

const LiveDataContext = createContext<LiveDataValue | null>(null);

/** Owns the single WebSocket connection and shared polling for the whole
 * authenticated app, so navigating between pages doesn't reconnect or lose
 * live state - every page reads from this one source. */
export function LiveDataProvider({ onSessionExpired, children }: { onSessionExpired: () => void; children: ReactNode }) {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [pillars, setPillars] = useState<PillarStatus[]>([]);
  const [events, setEvents] = useState<RiskEvent[]>([]);
  const [live, setLive] = useState(false);
  const [currentUser, setCurrentUser] = useState<UserSummary | null>(null);
  const listenersRef = useRef<Set<EventListener>>(new Set());

  useEffect(() => {
    let cancelled = false;

    async function refresh() {
      try {
        const [m, p, e] = await Promise.all([
          getMetrics(),
          getPillarStatuses(),
          getEvents({ limit: MAX_FEED_EVENTS }),
        ]);
        if (cancelled) return;
        setMetrics(m);
        setPillars(p);
        setEvents(e);
      } catch (err) {
        if (err instanceof Error && err.message.includes("Session expired")) {
          onSessionExpired();
        }
      }
    }

    getMe()
      .then((user) => !cancelled && setCurrentUser(user))
      .catch(() => {
        /* handled by the next poll's session-expired check */
      });

    refresh();
    const interval = setInterval(refresh, POLL_INTERVAL_MS);

    const ws = connectLiveSocket((msg) => {
      if (msg.type === "heartbeat") {
        setLive(true);
      } else if (msg.type === "risk_event") {
        setEvents((prev) => [msg.data, ...prev.filter((e) => e.id !== msg.data.id)].slice(0, MAX_FEED_EVENTS));
        listenersRef.current.forEach((listener) => listener(msg.data));
      }
    });
    if (ws) {
      ws.onopen = () => setLive(true);
      ws.onclose = () => setLive(false);
    }

    return () => {
      cancelled = true;
      clearInterval(interval);
      ws?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const value = useMemo<LiveDataValue>(
    () => ({
      metrics,
      pillars,
      events,
      live,
      currentUser,
      subscribeToEvents: (listener) => {
        listenersRef.current.add(listener);
        return () => listenersRef.current.delete(listener);
      },
    }),
    [metrics, pillars, events, live, currentUser],
  );

  return <LiveDataContext.Provider value={value}>{children}</LiveDataContext.Provider>;
}

export function useLiveData(): LiveDataValue {
  const ctx = useContext(LiveDataContext);
  if (!ctx) throw new Error("useLiveData must be used within a LiveDataProvider");
  return ctx;
}
