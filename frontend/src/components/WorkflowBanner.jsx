import React from "react";
import { ArrowRight } from "lucide-react";

const STAGES = [
  "PERCEIVE",
  "REASON",
  "PLAN",
  "APPROVE",
  "ACT",
  "OBSERVE",
  "VERIFY",
  "REPLAN",
  "COMPLETE",
];

export default function WorkflowBanner({ activeStage = "PERCEIVE" }) {
  const current = String(activeStage || "PERCEIVE").toUpperCase();
  const activeIdx = STAGES.indexOf(current);

  return (
    <div className="glass-card rounded-xl p-3 overflow-x-auto">
      <div className="flex items-center gap-1.5 min-w-max">
        {STAGES.map((stage, idx) => {
          const isCurrent = stage === current;
          const isPast = activeIdx > idx;
          return (
            <React.Fragment key={stage}>
              <div
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold tracking-wide transition-colors ${
                  isCurrent
                    ? "bg-gradient-to-r from-blue-600 to-violet-600 text-white shadow-md shadow-indigo-500/25"
                    : isPast
                    ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                    : "bg-navy-800/80 text-slate-400 border border-slate-700/50"
                }`}
              >
                {stage}
              </div>
              {idx < STAGES.length - 1 && (
                <ArrowRight className="w-3.5 h-3.5 text-slate-500 shrink-0" />
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
