import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  RefreshCw,
  Target,
  TrendingUp,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function DashboardPage() {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadMetrics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await deadlinePilotApi.getDashboardMetrics();
      if (!data || typeof data !== "object" || !data.kpis) {
        throw new Error("Unexpected response format from /api/dashboard/metrics.");
      }
      setMetrics(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMetrics();
  }, [loadMetrics]);

  if (loading) {
    return <div className="text-slate-400 text-sm p-8">Loading live database metrics...</div>;
  }

  if (error) {
    return (
      <div className="glass-card rounded-2xl p-6 border-rose-500/30 space-y-4 max-w-2xl">
        <div className="flex items-start gap-3 text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold text-white">Failed to load dashboard metrics</div>
            <p className="text-rose-200/90">{error}</p>
            <p className="text-xs text-slate-400 pt-1">
              If your backend is hosted on Render Free tier, it may take 30–50 seconds to wake up on the first request.
            </p>
          </div>
        </div>
        <button
          onClick={loadMetrics}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 border border-rose-400/40 text-xs font-semibold text-rose-100"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry Dashboard Load
        </button>
      </div>
    );
  }

  const kpis = metrics?.kpis || {};
  const weeklyChart = Array.isArray(metrics?.weekly_chart) ? metrics.weekly_chart : [];
  const recommendations = Array.isArray(metrics?.recommendations) ? metrics.recommendations : [];
  const upcomingDeadlines = Array.isArray(metrics?.upcoming_deadlines) ? metrics.upcoming_deadlines : [];
  const recentActivity = Array.isArray(metrics?.recent_activity) ? metrics.recent_activity : [];

  const cards = [
    { label: "Total Goals", value: kpis.total_goals ?? 0, sub: `${kpis.active_goals ?? 0} active`, icon: Target, color: "text-sky-400" },
    { label: "Total Tasks", value: kpis.total_tasks ?? 0, sub: `${kpis.pending_tasks ?? 0} pending`, icon: Clock, color: "text-indigo-400" },
    { label: "AI Completed", value: kpis.completed_tasks ?? 0, sub: `${kpis.completion_percentage ?? 0}% verified`, icon: Zap, color: "text-emerald-400" },
    { label: "Student Mastery", value: kpis.student_completed_tasks ?? 0, sub: `${kpis.student_completion_percentage ?? 0}% confirmed`, icon: CheckCircle2, color: "text-violet-400" },
    { label: "Overdue / Failed", value: `${kpis.overdue_tasks ?? 0} / ${kpis.failed_tasks ?? 0}`, sub: "Requires attention", icon: AlertCircle, color: "text-rose-400" },
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Executive Dashboard</h1>
          <p className="text-sm text-slate-400">Live telemetry from SQLite & Agent Orchestrator</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={loadMetrics}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-navy-800 hover:bg-navy-700 border border-indigo-500/25 text-xs font-medium text-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
          <Link
            to="/command-center"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 text-xs font-semibold text-white"
          >
            + New Goal
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="glass-card rounded-2xl p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">{c.label}</span>
                <Icon className={`w-4 h-4 ${c.color}`} />
              </div>
              <div className="text-2xl font-bold text-white">{c.value}</div>
              <div className="text-xs text-slate-400">{c.sub}</div>
            </div>
          );
        })}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Weekly Progress Chart */}
        <div className="lg:col-span-7 glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-sky-400" />
              <h2 className="font-semibold text-white">Weekly Study Workload (Hours)</h2>
            </div>
            <span className="text-xs text-slate-400">Planned vs AI Completed</span>
          </div>
          <div className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height={256} minWidth={0}>
              <BarChart data={weeklyChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0a0f24",
                    borderColor: "#3b82f6",
                    borderRadius: "10px",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="planned_hours" name="Planned Hours" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                <Bar dataKey="completed_hours" name="Completed Hours" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* AI Recommendations & Upcoming Deadlines */}
        <div className="lg:col-span-5 space-y-6">
          <div className="glass-card rounded-2xl p-6 space-y-3">
            <h2 className="font-semibold text-white">AI Recommendations</h2>
            <ul className="space-y-2.5">
              {recommendations.map((rec, i) => (
                <li key={i} className="text-xs text-slate-300 bg-navy-800/70 border border-indigo-500/20 rounded-xl p-3">
                  {rec}
                </li>
              ))}
            </ul>
          </div>

          <div className="glass-card rounded-2xl p-6 space-y-3">
            <h2 className="font-semibold text-white">Upcoming Deadlines</h2>
            {upcomingDeadlines.length === 0 ? (
              <div className="text-xs text-slate-400">No goals created yet.</div>
            ) : (
              <div className="space-y-2.5">
                {upcomingDeadlines.map((d) => (
                  <div
                    key={d.goal_id}
                    className="flex items-center justify-between gap-3 bg-navy-800/60 border border-slate-700/50 rounded-xl p-3"
                  >
                    <div className="min-w-0">
                      <div className="text-sm font-medium text-white truncate">{d.title}</div>
                      <div className="text-xs text-slate-400">
                        Due {d.deadline} ({d.days_left}d left) • v{d.plan_version}
                      </div>
                    </div>
                    <StatusBadge value={d.status} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-white">Recent Autonomous Activity</h2>
          <Link to="/activity" className="text-xs text-sky-400 hover:underline">
            View Full Trace Center →
          </Link>
        </div>
        {recentActivity.length === 0 ? (
          <div className="text-xs text-slate-400">No agent activity recorded yet.</div>
        ) : (
          <div className="grid md:grid-cols-2 gap-3">
            {recentActivity.map((a) => (
              <div
                key={a.id}
                className="flex items-start justify-between gap-3 p-3.5 rounded-xl bg-navy-800/60 border border-slate-700/40"
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300">
                      {a.stage}
                    </span>
                    <span className="text-xs font-medium text-white truncate">{a.title}</span>
                  </div>
                  <p className="text-xs text-slate-400 line-clamp-2">{a.detail}</p>
                </div>
                <span className={`text-[11px] font-semibold ${a.success ? "text-emerald-400" : "text-rose-400"}`}>
                  {a.success ? "OK" : "ERR"}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
