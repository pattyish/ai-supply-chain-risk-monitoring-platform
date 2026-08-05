import { useState } from "react";
import { login } from "../api/client";
import { ThemeToggle } from "../components/ThemeToggle";

export function Login({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [email, setEmail] = useState("sarah.chen@supplyguard.io");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(email, password);
      onLoggedIn();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Login failed.";
      const isNetworkError = err instanceof TypeError;
      setError(
        isNetworkError
          ? `Couldn't reach the backend at the configured API URL. Is it running, and is this origin allowed in CORS_ORIGINS? (${message})`
          : message,
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center px-4">
      <div className="absolute right-4 top-4">
        <ThemeToggle />
      </div>
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-7 shadow-xl shadow-slate-200/60 dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none"
      >
        <div>
          <h1 className="bg-gradient-to-r from-blue-600 to-sky-400 bg-clip-text text-xl font-bold text-transparent">
            SupplyGuard
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-500">Supply-chain disruption management - demo login</p>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Email</label>
          <input
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        {error && <p className="text-xs text-red-500 dark:text-red-400">{error}</p>}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-gradient-to-r from-blue-600 to-sky-500 px-4 py-2 text-sm font-medium text-white shadow-sm shadow-blue-500/30 transition-transform hover:brightness-110 active:scale-[0.99] disabled:opacity-50"
        >
          {loading ? "Signing in..." : "Sign in"}
        </button>

        <p className="text-[11px] text-slate-400 dark:text-slate-600">
          Demo accounts: sarah.chen / alex.rivera / priya.nair / jordan.lee / morgan.blake / jamie.fox
          @supplyguard.io, shared password <code>supplyguard-demo</code>.
        </p>
      </form>
    </div>
  );
}
