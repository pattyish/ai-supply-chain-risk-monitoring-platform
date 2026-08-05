import { NavLink } from "react-router-dom";
import { useLiveData } from "../state/LiveDataContext";
import type { PillarName } from "../types/events";

const STATE_DOT: Record<string, string> = {
  online: "bg-emerald-400",
  processing: "bg-amber-400 animate-pulse",
  offline: "bg-slate-400 dark:bg-slate-600",
};

interface NavItem {
  to: string;
  label: string;
  exact?: boolean;
  pillar?: PillarName;
  icon: React.ReactNode;
}

interface NavSection {
  label: string | null;
  items: NavItem[];
}

const ICON_PROPS = {
  xmlns: "http://www.w3.org/2000/svg",
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.75,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  className: "h-4 w-4 shrink-0",
};

const NAV_SECTIONS: NavSection[] = [
  {
    label: null,
    items: [
      {
        to: "/",
        label: "Overview",
        exact: true,
        icon: (
          <svg {...ICON_PROPS}>
            <rect x="3" y="3" width="7" height="9" rx="1.5" />
            <rect x="14" y="3" width="7" height="5" rx="1.5" />
            <rect x="14" y="12" width="7" height="9" rx="1.5" />
            <rect x="3" y="16" width="7" height="5" rx="1.5" />
          </svg>
        ),
      },
      {
        to: "/cases",
        label: "Risk Cases",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M12 9v4M12 17h.01" />
            <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          </svg>
        ),
      },
    ],
  },
  {
    label: "Supply Chain",
    items: [
      {
        to: "/suppliers",
        label: "Suppliers",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M3 21h18M5 21V7l7-4 7 4v14M9 9h1M9 13h1M14 9h1M14 13h1" />
          </svg>
        ),
      },
      {
        to: "/components",
        label: "Components",
        icon: (
          <svg {...ICON_PROPS}>
            <rect x="4" y="4" width="16" height="16" rx="2" />
            <path d="M4 9h16M9 21V9" />
          </svg>
        ),
      },
      {
        to: "/purchase-orders",
        label: "Purchase Orders",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M9 2h6l1 4H8z" />
            <path d="M4 6h16l-1.5 14a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2z" />
          </svg>
        ),
      },
      {
        to: "/shipments",
        label: "Shipments",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M3 16V6a1 1 0 0 1 1-1h9v11" />
            <path d="M13 9h4l3 3v4h-7" />
            <circle cx="7" cy="18" r="1.5" />
            <circle cx="17" cy="18" r="1.5" />
          </svg>
        ),
      },
      {
        to: "/inventory",
        label: "Inventory",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M3 7l9-4 9 4-9 4-9-4z" />
            <path d="M3 7v10l9 4 9-4V7M12 11v10" />
          </svg>
        ),
      },
      {
        to: "/production",
        label: "Production",
        icon: (
          <svg {...ICON_PROPS}>
            <circle cx="7" cy="18" r="2" />
            <circle cx="17" cy="18" r="2" />
            <path d="M5 18V6a1 1 0 0 1 1-1h3v13M9 12h6l3 4" />
          </svg>
        ),
      },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        to: "/pillars/vision",
        label: "Facility Monitoring",
        pillar: "vision",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z" />
            <circle cx="12" cy="12" r="3" />
          </svg>
        ),
      },
      {
        to: "/pillars/nlp",
        label: "News Monitoring",
        pillar: "nlp",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
          </svg>
        ),
      },
      {
        to: "/pillars/forecasting",
        label: "Delay Forecasting",
        pillar: "forecasting",
        icon: (
          <svg {...ICON_PROPS}>
            <path d="M3 3v18h18" />
            <path d="M7 15l4-5 3 3 5-7" />
          </svg>
        ),
      },
    ],
  },
  {
    label: null,
    items: [
      {
        to: "/agent",
        label: "Copilot",
        pillar: "agent",
        icon: (
          <svg {...ICON_PROPS}>
            <rect x="4" y="8" width="16" height="12" rx="2" />
            <path d="M12 8V4M9 4h6" />
            <circle cx="9" cy="14" r="1" fill="currentColor" stroke="none" />
            <circle cx="15" cy="14" r="1" fill="currentColor" stroke="none" />
          </svg>
        ),
      },
    ],
  },
  {
    label: "Administration",
    items: [
      {
        to: "/admin/users",
        label: "Users",
        icon: (
          <svg {...ICON_PROPS}>
            <circle cx="9" cy="8" r="3" />
            <path d="M2 21v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2" />
            <path d="M17 8a3 3 0 1 1 3 3M21 21v-2a4 4 0 0 0-3-3.87" />
          </svg>
        ),
      },
    ],
  },
];

export function Sidebar() {
  const { pillars } = useLiveData();
  const byName = new Map(pillars.map((p) => [p.name, p]));

  return (
    <nav className="flex h-full w-56 shrink-0 flex-col overflow-y-auto border-r border-slate-200 bg-white/60 px-3 py-6 backdrop-blur dark:border-slate-800 dark:bg-slate-900/40">
      <div className="mb-6 px-2">
        <h1 className="bg-gradient-to-r from-blue-600 to-sky-400 bg-clip-text text-lg font-bold text-transparent">
          SupplyGuard
        </h1>
        <p className="text-[11px] text-slate-500 dark:text-slate-500">Disruption Management</p>
      </div>

      <div className="flex flex-col gap-4">
        {NAV_SECTIONS.map((section, i) => (
          <div key={section.label ?? `section-${i}`}>
            {section.label && (
              <p className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-600">
                {section.label}
              </p>
            )}
            <ul className="flex flex-col gap-1">
              {section.items.map((item) => {
                const state = item.pillar ? byName.get(item.pillar)?.state : undefined;
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.exact}
                      className={({ isActive }) =>
                        `group flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors ${
                          isActive
                            ? "bg-blue-50 font-medium text-blue-700 dark:bg-blue-600/15 dark:text-blue-300"
                            : "text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                        }`
                      }
                    >
                      {item.icon}
                      <span className="flex-1">{item.label}</span>
                      {item.pillar && <span className={`h-1.5 w-1.5 rounded-full ${STATE_DOT[state ?? "offline"]}`} />}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </nav>
  );
}
