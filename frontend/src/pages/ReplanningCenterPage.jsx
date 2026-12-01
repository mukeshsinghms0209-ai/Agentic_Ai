import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ArrowRight, CheckCircle2, RefreshCw } from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import WorkflowBanner from "../components/WorkflowBanner";

export default function ReplanningCenterPage() {
  const { activeGoal, activeGoalId, refreshGoals } = useApp();
  const [reason, setReason] = useState("I could not study yesterday because I had college work.");
  const [missedDays, setMissedDays] = useState(1);
  const [newDailyHours, setNewDailyHours] = useState("");
  const [replanResult, setReplanResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = useCallback(async () => {
    if (!activeGoalId) return;
    try {
      const res = await deadlinePilotApi.getHistory(activeGoalId);
      setHistory(res.replanning_history || []);
      if (!replanResult && res.replanning_history?.length > 0) {
        setReplanResult(res.replanning_history[0]);
      }
    } catch {
      // ignore
    }
  }, [activeGoalId, replanResult]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleTriggerReplan = async () => {
    if (!activeGoalId || !reason.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await deadlinePilotApi.replan({
        goal_id: activeGoalId,
        reason: reason.trim(),
        missed_days: Number(missedDays) || 1,
        new_available_hours_per_day: newDailyHours ? Number(newDailyHours) : null,
      });
      setReplanResult(res);
      await refreshGoals(activeGoalId);
      await loadHistory();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  if (!activeGoal) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-slate-300 max-w-xl mx-auto">
        Create and approve a goal first to demonstrate autonomous replanning.
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-white">Autonomous Replanning Center</h1>
        <p className="text-sm text-slate-400">
          Report schedule disruptions, preserve completed work, and compare OLD PLAN vs NEW PLAN side by side
        </p>
      </div>

      <WorkflowBanner activeStage="REPLAN" />

      {/* Trigger Form */}
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2 text-amber-300 text-sm font-semibold">
          <AlertTriangle className="w-4 h-4" />
          Report Missed Session or Schedule Disruption ({activeGoal.title})
        </div>

        <div className="grid md:grid-cols-12 gap-3">
          <input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Describe what happened..."
            className="md:col-span-6 bg-navy-900 border border-indigo-500/25 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-blue-400"
          />
          <div className="md:col-span-2 flex items-center gap-2 bg-navy-900 border border-indigo-500/25 rounded-xl px-3 py-2 text-xs">
            <span className="text-slate-400">Missed Days:</span>
            <input
              type="number"
              min={0}
              max={15}
              value={missedDays}
              onChange={(e) => setMissedDays(e.target.value)}
              className="w-12 bg-transparent text-white font-semibold focus:outline-none"
            />
          </div>
          <div className="md:col-span-2 flex items-center gap-2 bg-navy-900 border border-indigo-500/25 rounded-xl px-3 py-2 text-xs">
            <span className="text-slate-400">New Hrs/Day:</span>
            <input
              type="number"
              min={1}
              max={14}
              step={0.5}
              placeholder="Auto"
              value={newDailyHours}
              onChange={(e) => setNewDailyHours(e.target.value)}
              className="w-14 bg-transparent text-white font-semibold focus:outline-none"
            />
          </div>
          <button
            onClick={handleTriggerReplan}
            disabled={loading}
            className="md:col-span-2 inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-gradient-to-r from-amber-500 to-rose-600 hover:from-amber-400 hover:to-rose-500 text-xs font-semibold text-white disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            {loading ? "Replanning..." : "Auto Replan"}
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">{error}</div>
        )}
      </div>

      {/* OLD vs NEW Comparison */}
      {replanResult && (
        <div className="space-y-5">
          <div className="glass-card rounded-2xl p-5 border-indigo-500/35 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <span>Plan v{replanResult.from_version}</span>
                <ArrowRight className="w-4 h-4 text-sky-400" />
                <span className="text-emerald-300">Plan v{replanResult.to_version}</span>
              </div>
              <div className="flex items-center gap-3 text-xs">
                <span className="text-emerald-300 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Preserved Tasks: {(replanResult.preserved_task_ids || []).length}
                </span>
                <span className="text-sky-300">
                  Rescheduled: {(replanResult.rescheduled_task_ids || []).length}
                </span>
              </div>
            </div>
            <div className="text-xs text-amber-200 bg-amber-500/10 border border-amber-500/20 rounded-xl p-3">
              <strong>Detected Problem:</strong> {replanResult.detected_problem}
            </div>
            <p className="text-sm text-slate-200 leading-relaxed">{replanResult.explanation}</p>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            {/* OLD PLAN */}
            <div className="glass-card rounded-2xl p-5 space-y-3 border-slate-700">
              <h3 className="font-semibold text-slate-300 text-sm">
                OLD PLAN (v{replanResult.from_version})
              </h3>
              <div className="space-y-2.5">
                {(replanResult.old_schedule || []).map((day, idx) => (
                  <div key={idx} className="p-3.5 rounded-xl bg-navy-900/70 border border-slate-800 space-y-2">
                    <div className="flex justify-between text-xs font-semibold text-slate-300">
                      <span>Day {day.day_number} • {day.schedule_date}</span>
                      <span>{day.allocated_hours}h / {day.available_hours}h</span>
                    </div>
                    {(day.items || []).map((it, i) => (
                      <div key={i} className="text-xs text-slate-400 flex justify-between">
                        <span className="truncate pr-2">{it.title}</span>
                        <span>{it.duration_minutes}m</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </div>

            {/* NEW PLAN */}
            <div className="glass-card rounded-2xl p-5 space-y-3 border-emerald-500/35">
              <h3 className="font-semibold text-emerald-300 text-sm">
                NEW REVISED PLAN (v{replanResult.to_version})
              </h3>
              <div className="space-y-2.5">
                {(replanResult.new_schedule || []).map((day, idx) => (
                  <div key={idx} className="p-3.5 rounded-xl bg-navy-900/70 border border-emerald-500/20 space-y-2">
                    <div className="flex justify-between text-xs font-semibold text-white">
                      <span>Day {day.day_number} • {day.schedule_date}</span>
                      <span className="text-sky-300">{day.allocated_hours}h / {day.available_hours}h</span>
                    </div>
                    {(day.items || []).map((it, i) => (
                      <div key={i} className="text-xs text-slate-200 flex justify-between items-center">
                        <span className="truncate pr-2">
                          {it.preserved ? "✓ [Preserved] " : ""}
                          {it.title}
                        </span>
                        <span className="text-slate-400 shrink-0">{it.duration_minutes}m</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {history.length > 0 && (
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h3 className="font-semibold text-white text-sm">Replanning Audit Trail ({history.length})</h3>
          <div className="space-y-2">
            {history.map((h) => (
              <button
                key={h.id}
                onClick={() => setReplanResult(h)}
                className="w-full text-left p-3 rounded-xl bg-navy-800/70 hover:bg-navy-700 border border-slate-700/60 text-xs flex items-center justify-between"
              >
                <span className="text-slate-200 truncate pr-4">
                  v{h.from_version} → v{h.to_version}: {h.reason}
                </span>
                <span className="text-slate-400 shrink-0">{new Date(h.created_at).toLocaleString()}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
