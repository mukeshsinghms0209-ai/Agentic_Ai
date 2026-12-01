import React, { useEffect, useState } from "react";
import { Brain, CheckCircle2, History, RefreshCw } from "lucide-react";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function HistoryMemoryPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await deadlinePilotApi.getHistory();
        setData(res);
      } catch (err) {
        setError(extractErrorMessage(err));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) return <div className="text-sm text-slate-400 p-6">Loading persistent memory and history...</div>;
  if (error) return <div className="text-sm text-rose-300 p-6">{error}</div>;

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-white">History & Persistent Memory</h1>
        <p className="text-sm text-slate-400">
          Student preferences, weak areas, previous goals, completed tasks, and replanning records persisted in SQLite
        </p>
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Persistent Memory */}
        <div className="lg:col-span-5 glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Brain className="w-4 h-4 text-violet-400" />
            <h2 className="font-semibold text-white">Learned User Memory ({data?.user_memory?.length || 0})</h2>
          </div>
          {(data?.user_memory || []).length === 0 ? (
            <div className="text-xs text-slate-400">No long-term memory entries recorded yet.</div>
          ) : (
            <div className="space-y-2.5">
              {data.user_memory.map((m) => (
                <div key={m.id} className="p-3 rounded-xl bg-navy-800/70 border border-indigo-500/20 space-y-1">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-violet-300">{m.memory_type}</span>
                    <span className="text-slate-400">Confidence {Math.round(m.confidence * 100)}%</span>
                  </div>
                  <div className="text-xs text-slate-200">{m.value}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Goals & Completed Tasks */}
        <div className="lg:col-span-7 space-y-6">
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center gap-2">
              <History className="w-4 h-4 text-sky-400" />
              <h2 className="font-semibold text-white">Previous & Active Goals ({data?.goals?.length || 0})</h2>
            </div>
            <div className="space-y-2.5">
              {(data?.goals || []).map((g) => (
                <div key={g.id} className="p-3.5 rounded-xl bg-navy-800/70 border border-slate-700/50 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-white truncate">{g.title}</div>
                    <div className="text-xs text-slate-400">
                      {g.subject} • Deadline {g.deadline} • Version v{g.plan_version}
                    </div>
                  </div>
                  <StatusBadge value={g.status} />
                </div>
              ))}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <h2 className="font-semibold text-white">Completed Tasks ({data?.completed_tasks?.length || 0})</h2>
            </div>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {(data?.completed_tasks || []).map((t) => (
                <div key={t.id} className="p-3 rounded-xl bg-navy-800/60 border border-slate-800 flex items-center justify-between text-xs">
                  <span className="text-slate-200">{t.title}</span>
                  <span className="text-emerald-300">
                    {t.student_completed ? "Student Mastered" : "AI Verified"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center gap-2">
              <RefreshCw className="w-4 h-4 text-amber-400" />
              <h2 className="font-semibold text-white">Replanning History ({data?.replanning_history?.length || 0})</h2>
            </div>
            <div className="space-y-2">
              {(data?.replanning_history || []).map((r) => (
                <div key={r.id} className="p-3 rounded-xl bg-navy-800/60 border border-slate-800 text-xs space-y-1">
                  <div className="font-semibold text-amber-200">
                    v{r.from_version} → v{r.to_version}: {r.reason}
                  </div>
                  <div className="text-slate-300">{r.explanation}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
