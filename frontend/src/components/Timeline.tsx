import { useState } from "react";
import { SeverityBadge } from "./Badges";
import type { Severity } from "../types/events";
import type { TimelineEntryOut } from "../types/cases";

const ICON_PROPS = {
  xmlns: "http://www.w3.org/2000/svg",
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  className: "h-3.5 w-3.5",
};

const ICONS: Record<string, React.ReactNode> = {
  case_created: (
    <svg {...ICON_PROPS}>
      <path d="M6 21V4" />
      <path d="M6 4h13l-3 4 3 4H6" />
    </svg>
  ),
  severity_escalated: (
    <svg {...ICON_PROPS}>
      <path d="M10.3 4.3 2.5 18a1.5 1.5 0 0 0 1.3 2.3h16.4a1.5 1.5 0 0 0 1.3-2.3L13.7 4.3a1.5 1.5 0 0 0-3.4 0Z" />
      <path d="M12 9v4" />
      <path d="M12 16.5h.01" />
    </svg>
  ),
  event_linked: (
    <svg {...ICON_PROPS}>
      <path d="M9 17H7a5 5 0 0 1 0-10h2" />
      <path d="M15 7h2a5 5 0 1 1 0 10h-2" />
      <path d="M8 12h8" />
    </svg>
  ),
  recommendations_generated: (
    <svg {...ICON_PROPS}>
      <path d="M9 18h6" />
      <path d="M10 22h4" />
      <path d="M12 2a6 6 0 0 0-4 10.5c.6.6 1 1.5 1 2.5h6c0-1 .4-1.9 1-2.5A6 6 0 0 0 12 2Z" />
    </svg>
  ),
  status_changed: (
    <svg {...ICON_PROPS}>
      <path d="M3 12a9 9 0 0 1 15-6.7L21 8" />
      <path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 0 1-15 6.7L3 16" />
      <path d="M3 21v-5h5" />
    </svg>
  ),
  owner_assigned: (
    <svg {...ICON_PROPS}>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c0-4 3.5-6 8-6s8 2 8 6" />
    </svg>
  ),
  recommendation_selected: (
    <svg {...ICON_PROPS}>
      <path d="M20 6 9 17l-5-5" />
    </svg>
  ),
  recommendation_dismissed: (
    <svg {...ICON_PROPS}>
      <path d="M18 6 6 18" />
      <path d="M6 6l12 12" />
    </svg>
  ),
  outcome_recorded: (
    <svg {...ICON_PROPS}>
      <path d="M9 3h6a1 1 0 0 1 1 1v1H8V4a1 1 0 0 1 1-1Z" />
      <path d="M6 5h12v15a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V5Z" />
      <path d="m9 13 2 2 4-4" />
    </svg>
  ),
};

const DEFAULT_ICON = (
  <svg {...ICON_PROPS}>
    <circle cx="12" cy="12" r="3" fill="currentColor" stroke="none" />
  </svg>
);

const BADGE_STYLES: Record<string, string> = {
  case_created: "bg-blue-100 text-blue-600 dark:bg-blue-500/20 dark:text-blue-300",
  severity_escalated: "bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-300",
  event_linked: "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400",
  recommendations_generated: "bg-purple-100 text-purple-600 dark:bg-purple-500/20 dark:text-purple-300",
  status_changed: "bg-amber-100 text-amber-600 dark:bg-amber-500/20 dark:text-amber-300",
  owner_assigned: "bg-indigo-100 text-indigo-600 dark:bg-indigo-500/20 dark:text-indigo-300",
  recommendation_selected: "bg-emerald-100 text-emerald-600 dark:bg-emerald-500/20 dark:text-emerald-300",
  recommendation_dismissed: "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400",
  outcome_recorded: "bg-teal-100 text-teal-600 dark:bg-teal-500/20 dark:text-teal-300",
};
const DEFAULT_BADGE = "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400";

const LABELS: Record<string, string> = {
  case_created: "Case Opened",
  severity_escalated: "Severity Escalated",
  event_linked: "Event Linked",
  recommendations_generated: "Recommendations Generated",
  status_changed: "Status Changed",
  owner_assigned: "Owner Assigned",
  recommendation_selected: "Recommendation Selected",
  recommendation_dismissed: "Recommendation Dismissed",
  outcome_recorded: "Outcome Recorded",
};

function labelFor(entryType: string): string {
  return LABELS[entryType] ?? entryType.replaceAll("_", " ").replace(/^\w/, (c) => c.toUpperCase());
}

function timeAgo(iso: string): string {
  const diffSec = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (diffSec < 60) return "just now";
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHour = Math.round(diffMin / 60);
  if (diffHour < 24) return `${diffHour}h ago`;
  const diffDay = Math.round(diffHour / 24);
  return `${diffDay}d ago`;
}

// Consecutive "event_linked" entries are the noisiest, most repetitive type -
// collapse runs of 2+ into a single expandable row instead of one row each.
type TimelineItem = { kind: "entry"; entry: TimelineEntryOut } | { kind: "group"; entries: TimelineEntryOut[] };

function groupEntries(entries: TimelineEntryOut[]): TimelineItem[] {
  const items: TimelineItem[] = [];
  let i = 0;
  while (i < entries.length) {
    if (entries[i].entry_type === "event_linked") {
      let j = i;
      const run: TimelineEntryOut[] = [];
      while (j < entries.length && entries[j].entry_type === "event_linked") {
        run.push(entries[j]);
        j++;
      }
      items.push(run.length > 1 ? { kind: "group", entries: run } : { kind: "entry", entry: run[0] });
      i = j;
    } else {
      items.push({ kind: "entry", entry: entries[i] });
      i++;
    }
  }
  return items;
}

function Badge({ entryType }: { entryType: string }) {
  return (
    <span
      className={`relative z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ring-4 ring-white dark:ring-slate-900 ${
        BADGE_STYLES[entryType] ?? DEFAULT_BADGE
      }`}
    >
      {ICONS[entryType] ?? DEFAULT_ICON}
    </span>
  );
}

function EntryRow({ entry }: { entry: TimelineEntryOut }) {
  const isEscalation = entry.entry_type === "severity_escalated" && entry.previous_value && entry.new_value;
  return (
    <li className="relative flex gap-3">
      <Badge entryType={entry.entry_type} />
      <div className="min-w-0 flex-1 pb-0.5 pt-0.5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
          <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{labelFor(entry.entry_type)}</p>
          <time className="shrink-0 text-[11px] text-slate-400 dark:text-slate-500" title={new Date(entry.created_at).toLocaleString()}>
            {timeAgo(entry.created_at)}
          </time>
        </div>
        {isEscalation ? (
          <div className="mt-1 flex items-center gap-1.5">
            <SeverityBadge severity={entry.previous_value as Severity} />
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" className="h-3 w-3 text-slate-400">
              <path d="M5 12h14M13 6l6 6-6 6" />
            </svg>
            <SeverityBadge severity={entry.new_value as Severity} />
          </div>
        ) : (
          <p className="mt-0.5 text-xs leading-snug text-slate-500 dark:text-slate-400">{entry.description}</p>
        )}
        {entry.actor && (
          <p className="mt-0.5 text-[11px] text-slate-400 dark:text-slate-500">by {entry.actor.name}</p>
        )}
      </div>
    </li>
  );
}

function GroupRow({ entries }: { entries: TimelineEntryOut[] }) {
  const [expanded, setExpanded] = useState(false);
  const latest = entries[entries.length - 1];

  return (
    <li className="relative flex gap-3">
      <Badge entryType="event_linked" />
      <div className="min-w-0 flex-1 pb-0.5 pt-0.5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
          <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{entries.length} events linked</p>
          <time className="shrink-0 text-[11px] text-slate-400 dark:text-slate-500" title={new Date(latest.created_at).toLocaleString()}>
            {timeAgo(latest.created_at)}
          </time>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="mt-0.5 text-xs text-blue-600 hover:underline dark:text-blue-400"
        >
          {expanded ? "Hide events" : `Show all ${entries.length}`}
        </button>
        {expanded && (
          <ul className="mt-2 space-y-2 border-l border-slate-200 pl-3 dark:border-slate-800">
            {entries.map((entry) => (
              <li key={entry.id} className="text-xs">
                <span className="text-slate-400 dark:text-slate-500" title={new Date(entry.created_at).toLocaleString()}>
                  {timeAgo(entry.created_at)}
                </span>{" "}
                <span className="text-slate-600 dark:text-slate-400">{entry.description}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}

export function Timeline({ entries }: { entries: TimelineEntryOut[] }) {
  if (entries.length === 0) {
    return <p className="text-xs text-slate-400 dark:text-slate-500">No timeline entries yet.</p>;
  }

  const items = groupEntries(entries);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      <div className="relative">
        <span
          className="absolute left-[13px] top-2 bottom-2 w-px bg-slate-200 dark:bg-slate-800"
          aria-hidden="true"
        />
        <ol className="space-y-4">
          {items.map((item, idx) =>
            item.kind === "group" ? (
              <GroupRow key={`group-${item.entries[0].id}`} entries={item.entries} />
            ) : (
              <EntryRow key={item.entry.id ?? idx} entry={item.entry} />
            ),
          )}
        </ol>
      </div>
    </div>
  );
}
