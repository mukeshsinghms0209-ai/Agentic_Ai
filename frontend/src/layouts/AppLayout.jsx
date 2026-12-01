import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  BookOpen,
  CalendarClock,
  CheckSquare,
  Compass,
  History,
  LayoutDashboard,
  RefreshCw,
  Rocket,
  Sparkles,
  Terminal,
  AlertTriangle,
  LogOut,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { useAuth } from "../context/AuthContext";
import { getActiveApiBaseUrl, setRuntimeApiBaseUrl } from "../services/api";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/command-center", label: "AI Command Center", icon: Terminal },
  { to: "/planner", label: "Smart Planner", icon: CalendarClock },
  { to: "/tasks", label: "Task Management", icon: CheckSquare },
  { to: "/activity", label: "Agent Activity", icon: Activity },
  { to: "/study", label: "Study Assistant", icon: BookOpen },
  { to: "/replan", label: "Replanning Center", icon: RefreshCw },
  { to: "/history", label: "History & Memory", icon: History },
];

export default function AppLayout() {
  const { health, goals, activeGoalId, selectGoal, refreshHealth, refreshGoals } = useApp();
  const { user, signOut } = useAuth();
  const [backendUrlInput, setBackendUrlInput] = useState(() => getActiveApiBaseUrl());

  const handleConnectBackend = async (e) => {
    e.preventDefault();
    setRuntimeApiBaseUrl(backendUrlInput);
    const res = await refreshHealth();
    if (res?.status === "ok") {
      window.location.reload();
    } else {
      await refreshGoals();
    }
  };

  return (
    <div className="min-h-screen flex bg-[#050814] text-slate-100">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-indigo-500/15 bg-[#080d20] flex flex-col">
        <div className="p-5 border-b border-indigo-500/15">
          <NavLink to="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center shadow-lg shadow-blue-600/30">
              <Rocket className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="font-bold text-base tracking-tight text-white group-hover:text-sky-300 transition-colors">
                DeadlinePilot AI
              </div>
              <div className="text-[11px] text-indigo-300/80">Team NeuroNova</div>
            </div>
          </NavLink>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                isActive
                  ? "bg-indigo-600/20 text-sky-300 border border-indigo-500/30"
                  : "text-slate-400 hover:text-slate-100 hover:bg-white/5"
              }`
            }
          >
            <Compass className="w-4 h-4" />
            Overview & Home
          </NavLink>

          <div className="pt-2 pb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Autonomous Workspace
          </div>

          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? "bg-gradient-to-r from-blue-600/25 to-violet-600/20 text-white border border-blue-500/35 shadow-sm"
                      : "text-slate-400 hover:text-slate-100 hover:bg-white/5"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-indigo-500/15 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Backend Status</span>
            <span
              className={`font-medium ${
                health.status === "ok" ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {health.status === "ok" ? "Connected" : "Offline"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Gemini API</span>
            <span
              className={`font-medium ${
                health.gemini_configured ? "text-sky-400" : "text-amber-400"
              }`}
            >
              {health.gemini_configured ? health.gemini_model : "Key Missing"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Supabase</span>
            <span
              className={`font-medium ${
                health.supabase_configured ? "text-emerald-400" : "text-slate-500"
              }`}
            >
              {health.supabase_configured ? "Connected" : "Optional"}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-indigo-500/15 bg-[#070b1c]/90 backdrop-blur px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <Sparkles className="w-4 h-4 text-violet-400 shrink-0" />
            <span className="text-sm text-slate-300 truncate">
              Your Goals. Our Intelligence. Your Success.
            </span>
          </div>

          <div className="flex items-center gap-3">
            {goals.length > 0 && (
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-400 hidden sm:inline">Active Goal:</span>
                <select
                  value={activeGoalId}
                  onChange={(e) => selectGoal(e.target.value)}
                  className="bg-navy-800 border border-indigo-500/30 rounded-lg px-3 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-blue-400 max-w-[240px]"
                >
                  {goals.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.title} (v{g.plan_version})
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="hidden sm:block text-right leading-tight">
              <div className="text-xs text-slate-200 max-w-[180px] truncate">{user?.user_metadata?.full_name || user?.email?.split("@")[0] || "Student"}</div>
              <div className="text-[11px] text-slate-500 max-w-[180px] truncate">{user?.email}</div>
            </div>
            <button onClick={signOut} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-rose-500/10 hover:text-rose-200 hover:border-rose-500/40" title="Sign out">
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </header>

        {health.status === "offline" && (
          <div className="bg-rose-500/10 border-b border-rose-500/30 px-6 py-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs text-rose-200">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <span>
                <strong>Backend unreachable:</strong>{" "}
                {health.error || "Check that the FastAPI server is running or VITE_API_BASE_URL is configured on Vercel."}
              </span>
            </div>
            <form onSubmit={handleConnectBackend} className="flex flex-wrap items-center gap-2 shrink-0">
              <input
                type="url"
                value={backendUrlInput}
                onChange={(e) => setBackendUrlInput(e.target.value)}
                placeholder="https://your-service.onrender.com"
                className="bg-navy-900 border border-rose-400/40 rounded-lg px-2.5 py-1 text-xs text-white placeholder-slate-400 w-64 focus:outline-none focus:border-sky-400"
              />
              <button
                type="submit"
                className="px-2.5 py-1 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-medium"
              >
                Connect Render URL
              </button>
              <button
                type="button"
                onClick={refreshHealth}
                className="px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-400/40 text-rose-100 font-medium"
              >
                Retry
              </button>
            </form>
          </div>
        )}

        {!health.gemini_configured && health.status === "ok" && (
          <div className="bg-amber-500/10 border-b border-amber-500/30 px-6 py-2.5 flex items-center gap-3 text-xs text-amber-200">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              <strong>GEMINI_API_KEY</strong> is not set in{" "}
              <code className="px-1.5 py-0.5 rounded bg-black/40">backend/.env</code>. Set a valid Gemini key and
              restart the backend to run live AI goal parsing, tool selection, and study generation.
            </span>
          </div>
        )}

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
