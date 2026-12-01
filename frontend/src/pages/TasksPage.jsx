import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, RotateCcw, Sparkles } from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function TasksPage() {
  const { activeGoalId } = useApp();
  const [tasks, setTasks] = useState([]);
  const [filterStatus, setFilterStatus] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await deadlinePilotApi.getTasks({
        ...(activeGoalId ? { goal_id: activeGoalId } : {}),
        ...(filterStatus ? { status: filterStatus } : {}),
      });
      setTasks(res.tasks || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeGoalId, filterStatus]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const toggleStudentMastery = async (task) => {
    try {
      await deadlinePilotApi.updateTask(task.id, { student_completed: !task.student_completed });
      await loadTasks();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const retryFailedTask = async (task) => {
    try {
      await deadlinePilotApi.updateTask(task.id, { retry: true });
      await deadlinePilotApi.execute({ goal_id: task.goal_id, task_id: task.id, max_steps: 1 });
      await loadTasks();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Task Management</h1>
          <p className="text-sm text-slate-400">
            Separates AI tool preparation from student-confirmed learning mastery
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="bg-navy-800 border border-indigo-500/25 rounded-xl px-3 py-2 text-xs text-slate-200"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">PENDING</option>
            <option value="RUNNING">RUNNING</option>
            <option value="DONE">DONE</option>
            <option value="FAILED">FAILED</option>
            <option value="BLOCKED">BLOCKED</option>
          </select>
          <button
            onClick={loadTasks}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-navy-800 border border-indigo-500/25 text-xs text-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">{error}</div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400">Loading tasks...</div>
      ) : tasks.length === 0 ? (
        <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
          No tasks found for the current filter.
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {tasks.map((task) => (
            <div key={task.id} className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-semibold text-white text-base">{task.title}</h3>
                  <div className="text-xs text-slate-400 mt-0.5">
                    Topic: {task.topic} • {task.estimated_duration_minutes}m • Due {task.due_date}
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <StatusBadge value={task.priority} />
                  <StatusBadge value={task.status} />
                </div>
              </div>

              {task.description && <p className="text-xs text-slate-300">{task.description}</p>}

              {task.last_error && (
                <div className="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
                  {task.last_error}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800">
                <div className="flex items-center gap-3 text-xs">
                  <span className={task.ai_action_completed ? "text-sky-400 flex items-center gap-1" : "text-slate-500"}>
                    <Sparkles className="w-3.5 h-3.5" />
                    AI Action: {task.ai_action_completed ? "Verified" : "Pending"}
                  </span>
                  <span className={task.student_completed ? "text-emerald-400 flex items-center gap-1" : "text-slate-500"}>
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Student: {task.student_completed ? "Mastered" : "Not Yet"}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {task.status === "FAILED" && (
                    <button
                      onClick={() => retryFailedTask(task)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-xs text-amber-200"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Retry
                    </button>
                  )}
                  <button
                    onClick={() => toggleStudentMastery(task)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                      task.student_completed
                        ? "bg-emerald-500/20 border-emerald-500/40 text-emerald-200"
                        : "bg-navy-800 hover:bg-navy-700 border-indigo-500/30 text-slate-200"
                    }`}
                  >
                    {task.student_completed ? "Mastery Confirmed ✓" : "Mark Studied"}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
