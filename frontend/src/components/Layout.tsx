import { Outlet } from "react-router-dom";
import { useLiveData } from "../state/LiveDataContext";
import { Sidebar } from "./Sidebar";
import { ThemeToggle } from "./ThemeToggle";

export function Layout({ onLogout }: { onLogout: () => void }) {
  const { live, currentUser } = useLiveData();

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-slate-950">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex shrink-0 items-center justify-end gap-4 px-6 pt-6 pb-4">
          <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span className={`h-2 w-2 rounded-full ${live ? "bg-emerald-400" : "bg-slate-400 dark:bg-slate-600"}`} />
            {live ? "Live" : "Connecting..."}
          </div>
          {currentUser && (
            <div className="text-right text-xs leading-tight text-slate-500 dark:text-slate-400">
              <p className="font-medium text-slate-700 dark:text-slate-200">{currentUser.name}</p>
              <p className="capitalize text-slate-400 dark:text-slate-500">{currentUser.role.replaceAll("_", " ")}</p>
            </div>
          )}
          <ThemeToggle />
          <button
            onClick={onLogout}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-xs text-slate-600 hover:border-slate-400 hover:text-slate-800 dark:border-slate-700 dark:text-slate-300 dark:hover:border-slate-500 dark:hover:text-slate-100"
          >
            Log out
          </button>
        </header>
        <div className="flex-1 overflow-y-auto px-6 pb-6">
          <Outlet />
        </div>
      </div>
    </div>
  );
}
