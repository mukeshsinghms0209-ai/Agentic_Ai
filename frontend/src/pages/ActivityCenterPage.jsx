import React, { useCallback, useEffect, useState } from "react";
import { Activity, CheckCircle2, Clock, RefreshCw, Wrench, XCircle } from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";

export default function ActivityCenterPage() {
  const { activeGoalId } = useApp();
  const [data, setData] = useState({ activities: [], tool_executions: [], runs: [], registered_tools: [] });
  const [tab, setTab] = useState("traces");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadActivity = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await deadlinePilotApi.getActivity(activeGoalId || null, 100);
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeGoalId]);

  useEffect(() => {
    loadActivity();
  }, [loadActivity]);

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Agent Activity Center</h1>
          <p className="text-sm text-slate-400">
            Real execution traces, Gemini function calls, verification outcomes, and tool registry
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setTab("traces")}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold ${
              tab === "traces" ? "bg-blue-600 text-white" : "bg-navy-800 text-slate-300"
            }`}
          >
            Execution Traces ({data.activities.length})
          </button>
          <button
            onClick={() => setTab("tools")}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold ${
              tab === "tools" ? "bg-blue-600 text-white" : "bg-navy-800 text-slate-300"
            }`}
          >
            Tool Executions ({data.tool_executions.length})
          </button>
          <button
            onClick={() => setTab("registry")}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold ${
              tab === "registry" ? "bg-blue-600 text-white" : "bg-navy-800 text-slate-300"
            }`}
          >
            Tool Registry ({data.registered_tools.length})
          </button>
          <button
            onClick={loadActivity}
            className="p-2 rounded-xl bg-navy-800 border border-indigo-500/25 text-slate-200"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">{error}</div>
      )}

      {tab === "traces" && (
        <div className="space-y-3">
          {data.activities.length === 0 ? (
            <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
              No execution traces recorded yet. Generate and run a plan to inspect live agent events.
            </div>
          ) : (
            data.activities.map((act) => (
              <div key={act.id} className="glass-card rounded-2xl p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    {act.success ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    ) : (
                      <XCircle className="w-4 h-4 text-rose-400" />
                    )}
                    <span className="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 text-[11px] font-bold">
                      {act.stage}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-700/60 text-slate-200 text-[11px] font-mono">
                      {act.event_type}
                    </span>
                    <span className="font-semibold text-sm text-white">{act.title}</span>
                  </div>
                  <div className="flex items-center gap-3 text-xs text-slate-400">
                    {act.tool_name && <span className="text-sky-400 font-mono">{act.tool_name}()</span>}
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {act.duration_ms}ms
                    </span>
                    <span>{new Date(act.created_at).toLocaleTimeString()}</span>
                  </div>
                </div>
                {act.detail && <p className="text-xs text-slate-300">{act.detail}</p>}
                {(Object.keys(act.input || {}).length > 0 || Object.keys(act.output || {}).length > 0) && (
                  <div className="grid md:grid-cols-2 gap-3 pt-1 text-[11px] font-mono">
                    <pre className="bg-black/40 border border-slate-800 rounded-xl p-2.5 overflow-x-auto text-slate-300 max-h-36">
                      IN: {JSON.stringify(act.input, null, 2)}
                    </pre>
                    <pre className="bg-black/40 border border-slate-800 rounded-xl p-2.5 overflow-x-auto text-sky-200 max-h-36">
                      OUT: {JSON.stringify(act.output, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {tab === "tools" && (
        <div className="space-y-3">
          {data.tool_executions.length === 0 ? (
            <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
              No tool executions recorded yet.
            </div>
          ) : (
            data.tool_executions.map((te) => (
              <div key={te.id} className="glass-card rounded-2xl p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <Wrench className="w-4 h-4 text-sky-400" />
                    <span className="font-mono text-sm font-semibold text-white">{te.tool_name}()</span>
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-full border ${
                        te.verified
                          ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                          : "bg-rose-500/15 text-rose-300 border-rose-500/30"
                      }`}
                    >
                      {te.verified ? "VERIFIED" : "UNVERIFIED"}
                    </span>
                  </div>
                  <span className="text-xs text-slate-400">{te.duration_ms}ms</span>
                </div>
                <p className="text-xs text-slate-300">{te.verification_note}</p>
                {te.error_message && <p className="text-xs text-rose-300">{te.error_message}</p>}
                <pre className="bg-black/40 border border-slate-800 rounded-xl p-2.5 text-[11px] font-mono text-slate-300 overflow-x-auto max-h-40">
                  ARGS: {JSON.stringify(te.arguments, null, 2)}
                </pre>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "registry" && (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
          {data.registered_tools.map((tool) => (
            <div key={tool.name} className="glass-card rounded-xl p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-sky-300">{tool.name}()</span>
                <span className="text-[10px] uppercase px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300">
                  {tool.category}
                </span>
              </div>
              <p className="text-xs text-slate-400">{tool.description}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
