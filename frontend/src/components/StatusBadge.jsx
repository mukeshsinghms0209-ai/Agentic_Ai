import React from "react";

const STYLES = {
  DONE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  APPROVED: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  IN_PROGRESS: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  RUNNING: "bg-sky-500/15 text-sky-300 border-sky-500/30 animate-pulse",
  PENDING_APPROVAL: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  PENDING: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  BLOCKED: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  FAILED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  PAUSED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  STOPPED: "bg-slate-600/20 text-slate-300 border-slate-500/30",
  CRITICAL: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  HIGH: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  MEDIUM: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  LOW: "bg-slate-500/15 text-slate-300 border-slate-500/30",
};

export default function StatusBadge({ value, className = "" }) {
  const key = String(value || "PENDING").toUpperCase();
  const style = STYLES[key] || STYLES.PENDING;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${style} ${className}`}
    >
      {key.replaceAll("_", " ")}
    </span>
  );
}
