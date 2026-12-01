import React, { useCallback, useEffect, useState } from "react";
import {
  Check,
  Pause,
  Play,
  Plus,
  Square,
  Trash2,
  Zap,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import WorkflowBanner from "../components/WorkflowBanner";

export default function SmartPlannerPage() {
  const { activeGoal, activeGoalId, refreshGoals } = useApp();
  const [tasks, setTasks] = useState([]);
  const [schedule, setSchedule] = useState([]);
  const [dailyHours, setDailyHours] = useState(3);
  const [loading, setLoading] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [execSummary, setExecSummary] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadPlanData = useCallback(async () => {
    if (!activeGoalId) return;
    setLoading(true);
    setError("");
    try {
      const [tRes, sRes] = await Promise.all([
        deadlinePilotApi.getTasks({ goal_id: activeGoalId }),
        deadlinePilotApi.getSchedule(activeGoalId),
      ]);
      setTasks(tRes.tasks || []);
      setSchedule(sRes.schedule || []);
      if (activeGoal) {
        setDailyHours(activeGoal.available_hours_per_day);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeGoalId, activeGoal]);

  useEffect(() => {
    loadPlanData();
  }, [loadPlanData]);

  const handleTaskFieldChange = (idx, field, value) => {
    setTasks((prev) => prev.map((t, i) => (i === idx ? { ...t, [field]: value } : t)));
  };

  const handleAddDraftTask = () => {
    setTasks((prev) => [
      ...prev,
      {
        id: null,
        title: "New Study Task",
        description: "Focused practice and review",
        topic: activeGoal?.subject || "General",
        priority: "MEDIUM",
        estimated_duration_minutes: 60,
        execution_type: "AI_EXECUTABLE",
        assigned_tool: "generate_study_notes",
        status: "PENDING",
      },
    ]);
  };

  const handleRemoveDraftTask = (idx) => {
    setTasks((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleApprove = async () => {
    if (!activeGoalId) return;
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await deadlinePilotApi.approve({
        goal_id: activeGoalId,
        available_hours_per_day: Number(dailyHours),
        tasks: tasks.map((t) => ({
          id: t.id || null,
          title: t.title,
          description: t.description || "",
          topic: t.topic || "General",
          priority: t.priority || "MEDIUM",
          estimated_duration_minutes: Number(t.estimated_duration_minutes) || 60,
          due_date: t.due_date || null,
          execution_type: t.execution_type || "AI_EXECUTABLE",
          assigned_tool: t.assigned_tool || null,
          depends_on: t.depends_on || [],
        })),
      });
      setTasks(res.tasks || []);
      setSchedule(res.schedule || []);
      await refreshGoals(activeGoalId);
      setMessage("Plan approved and daily schedule locked in SQLite.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleExecute = async () => {
    if (!activeGoalId) return;
    setExecuting(true);
    setError("");
    setMessage("");
    try {
      const res = await deadlinePilotApi.execute({ goal_id: activeGoalId, max_steps: 6 });
      setExecSummary(res);
      setTasks(res.tasks || []);
      await refreshGoals(activeGoalId);
      await loadPlanData();
      setMessage(res.summary || "Autonomous execution cycle finished.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setExecuting(false);
    }
  };

  const handleControl = async (action) => {
    if (!activeGoalId) return;
    setError("");
    try {
      if (action === "pause") await deadlinePilotApi.pause({ goal_id: activeGoalId });
      if (action === "resume") await deadlinePilotApi.resume({ goal_id: activeGoalId });
      if (action === "stop") await deadlinePilotApi.stop({ goal_id: activeGoalId });
      await refreshGoals(activeGoalId);
      await loadPlanData();
      setMessage(`Execution ${action} command applied.`);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (!activeGoal) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-slate-300 max-w-xl mx-auto">
        No active goal selected yet. Go to AI Command Center to generate your first study plan.
      </div>
    );
  }

  const stage =
    activeGoal.status === "PENDING_APPROVAL"
      ? "APPROVE"
      : activeGoal.status === "IN_PROGRESS"
      ? "ACT"
      : activeGoal.status === "COMPLETED"
      ? "COMPLETE"
      : "PLAN";

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-white">{activeGoal.title}</h1>
            <StatusBadge value={activeGoal.status} />
          </div>
          <p className="text-sm text-slate-400 mt-1">{activeGoal.agent_reasoning}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2 bg-navy-800 border border-indigo-500/25 rounded-xl px-3 py-1.5 text-xs">
            <span className="text-slate-400">Daily Hours:</span>
            <input
              type="number"
              min={0.5}
              max={16}
              step={0.5}
              value={dailyHours}
              onChange={(e) => setDailyHours(e.target.value)}
              className="w-14 bg-transparent text-white font-semibold focus:outline-none"
            />
          </div>

          <button
            onClick={handleApprove}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white"
          >
            <Check className="w-3.5 h-3.5" />
            Approve Plan
          </button>

          <button
            onClick={handleExecute}
            disabled={executing || activeGoal.status === "PENDING_APPROVAL"}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-xs font-semibold text-white disabled:opacity-50"
          >
            <Zap className="w-3.5 h-3.5" />
            {executing ? "Executing..." : "Run Autonomous Agent"}
          </button>

          <button
            onClick={() => handleControl("pause")}
            className="p-2 rounded-xl bg-navy-800 hover:bg-navy-700 border border-slate-700 text-amber-300"
            title="Pause execution"
          >
            <Pause className="w-4 h-4" />
          </button>
          <button
            onClick={() => handleControl("resume")}
            className="p-2 rounded-xl bg-navy-800 hover:bg-navy-700 border border-slate-700 text-sky-300"
            title="Resume execution"
          >
            <Play className="w-4 h-4" />
          </button>
          <button
            onClick={() => handleControl("stop")}
            className="p-2 rounded-xl bg-navy-800 hover:bg-navy-700 border border-slate-700 text-rose-300"
            title="Stop execution"
          >
            <Square className="w-4 h-4" />
          </button>
        </div>
      </div>

      <WorkflowBanner activeStage={stage} />

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">{error}</div>
      )}
      {message && (
        <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-xs text-emerald-200">
          {message}
        </div>
      )}

      {execSummary && (
        <div className="glass-card rounded-2xl p-4 border-sky-500/30 space-y-2">
          <div className="text-xs font-semibold text-sky-300">LATEST EXECUTION RUN ({execSummary.run_id})</div>
          <div className="text-sm text-slate-200">{execSummary.summary}</div>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Editable Task Breakdown */}
        <div className="lg:col-span-7 glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-white">Task Breakdown (Editable Before Approval)</h2>
            <button
              onClick={handleAddDraftTask}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600/25 hover:bg-indigo-600/40 border border-indigo-500/30 text-xs text-indigo-200"
            >
              <Plus className="w-3.5 h-3.5" /> Add Task
            </button>
          </div>

          <div className="space-y-3">
            {tasks.map((t, idx) => (
              <div key={t.id || idx} className="p-4 rounded-xl bg-navy-800/70 border border-slate-700/60 space-y-3">
                <div className="flex items-center gap-2 justify-between">
                  <input
                    value={t.title}
                    onChange={(e) => handleTaskFieldChange(idx, "title", e.target.value)}
                    className="bg-transparent font-medium text-sm text-white flex-1 focus:outline-none border-b border-transparent focus:border-blue-400"
                  />
                  <StatusBadge value={t.status} />
                  {t.status !== "DONE" && (
                    <button
                      onClick={() => handleRemoveDraftTask(idx)}
                      className="text-slate-400 hover:text-rose-400 p-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-3 gap-2 text-xs">
                  <select
                    value={t.priority}
                    onChange={(e) => handleTaskFieldChange(idx, "priority", e.target.value)}
                    className="bg-navy-900 border border-slate-700 rounded-lg px-2 py-1.5 text-slate-200"
                  >
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </select>

                  <div className="flex items-center gap-1 bg-navy-900 border border-slate-700 rounded-lg px-2 py-1.5">
                    <input
                      type="number"
                      min={15}
                      max={360}
                      value={t.estimated_duration_minutes}
                      onChange={(e) => handleTaskFieldChange(idx, "estimated_duration_minutes", e.target.value)}
                      className="w-12 bg-transparent text-slate-200 focus:outline-none"
                    />
                    <span className="text-slate-400">min</span>
                  </div>

                  <select
                    value={t.execution_type}
                    onChange={(e) => handleTaskFieldChange(idx, "execution_type", e.target.value)}
                    className="bg-navy-900 border border-slate-700 rounded-lg px-2 py-1.5 text-slate-200"
                  >
                    <option value="AI_EXECUTABLE">AI Executable</option>
                    <option value="HYBRID">Hybrid</option>
                    <option value="STUDENT_TASK">Student Task</option>
                  </select>
                </div>

                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>Topic: {t.topic} • Scheduled: {t.scheduled_date || "Unscheduled"}</span>
                  {t.assigned_tool && <span className="text-sky-400 font-mono">{t.assigned_tool}()</span>}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Daily Schedule */}
        <div className="lg:col-span-5 glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-white">Daily Schedule (Plan v{activeGoal.plan_version})</h2>
            <span className="text-xs text-slate-400">{schedule.length} days</span>
          </div>

          <div className="space-y-3">
            {schedule.map((day) => (
              <div key={day.id} className="p-4 rounded-xl bg-navy-800/70 border border-indigo-500/20 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="text-sm font-semibold text-white">
                    Day {day.day_number} • {day.schedule_date}
                  </div>
                  <span className="text-xs text-sky-300">
                    {day.allocated_hours}h / {day.available_hours}h
                  </span>
                </div>
                {day.items.length === 0 ? (
                  <div className="text-xs text-slate-500">Buffer / Rest Day</div>
                ) : (
                  <div className="space-y-1.5">
                    {day.items.map((item, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between text-xs p-2 rounded-lg bg-navy-900/80 border border-slate-800"
                      >
                        <span className="text-slate-200 truncate pr-2">{item.title}</span>
                        <span className="text-slate-400 shrink-0">{item.duration_minutes}m</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
