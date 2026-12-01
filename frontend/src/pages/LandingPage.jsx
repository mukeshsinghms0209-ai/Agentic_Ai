import React from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Brain,
  CalendarCheck,
  CheckCircle2,
  Cpu,
  Layers,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Terminal,
} from "lucide-react";
import WorkflowBanner from "../components/WorkflowBanner";

const FEATURES = [
  {
    icon: Brain,
    title: "Goal Perception & Reasoning",
    desc: "Converts natural-language student goals into structured deadlines, weak areas, constraints, and dependencies.",
  },
  {
    icon: CalendarCheck,
    title: "Human-Approved Smart Planning",
    desc: "Generates capacity-fitted daily schedules that you can edit, reprioritize, and approve before execution begins.",
  },
  {
    icon: Cpu,
    title: "Real Gemini Function Calling",
    desc: "Selects and executes real Python tools for scheduling, study notes, quizzes, and database verification.",
  },
  {
    icon: ShieldCheck,
    title: "Observation & DB Verification",
    desc: "Never assumes success—verifies persisted outputs and separates AI actions from student mastery.",
  },
  {
    icon: RefreshCw,
    title: "Autonomous Replanning",
    desc: "Missed a day? Rebalances unfinished work, boosts weak areas, and preserves all completed progress.",
  },
  {
    icon: Layers,
    title: "Persistent Memory & Traces",
    desc: "Remembers weak topics and study habits across restarts with full auditable tool execution logs.",
  },
];

export default function LandingPage() {
  return (
    <div className="space-y-12 max-w-6xl mx-auto py-4">
      {/* Hero */}
      <section className="glass-card glow-border rounded-3xl p-8 md:p-12 relative overflow-hidden">
        <div className="absolute -top-24 -right-24 w-72 h-72 bg-violet-600/20 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute -bottom-24 -left-24 w-72 h-72 bg-blue-600/20 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 grid lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 text-indigo-200 text-xs font-medium">
              <Sparkles className="w-3.5 h-3.5 text-sky-400" />
              Team NeuroNova • Build to Ship – Series 2 • Autonomous Task Agents
            </div>

            <h1 className="text-4xl md:text-5xl font-extrabold tracking-tight text-white leading-[1.12]">
              Your Personal AI Agent for Every Academic Goal.
            </h1>

            <p className="text-slate-300 text-base md:text-lg leading-relaxed max-w-2xl">
              DeadlinePilot AI goes beyond chatbots. Tell it your exam or project deadline, review and approve
              its structured plan, watch it invoke real tools via Gemini Function Calling, and let it replan
              automatically whenever life disrupts your schedule.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link
                to="/command-center"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-white font-semibold shadow-lg shadow-blue-600/30 transition-all"
              >
                <Terminal className="w-4 h-4" />
                Start Planning
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-white/5 hover:bg-white/10 border border-indigo-500/30 text-slate-200 font-medium transition-all"
              >
                Open Live Dashboard
              </Link>
            </div>
          </div>

          {/* Product Preview Card */}
          <div className="lg:col-span-5">
            <div className="bg-[#060a19]/90 border border-indigo-500/25 rounded-2xl p-5 space-y-4 shadow-2xl">
              <div className="flex items-center justify-between text-xs">
                <span className="text-sky-300 font-semibold">AUTONOMOUS TRACE PREVIEW</span>
                <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                  VERIFIED
                </span>
              </div>
              <div className="p-3 rounded-xl bg-navy-800/80 border border-slate-700/60 text-xs text-slate-300">
                “I have a Python exam in 5 days, 3h/day. Weak in functions.”
              </div>
              <div className="space-y-2 text-xs">
                {[
                  ["PERCEIVE", "Extracted 5 topics, 15h budget, weak area: Functions"],
                  ["APPROVE", "Student approved 6-task dependency plan v1"],
                  ["ACT", "Gemini called generate_study_notes(topic='Functions')"],
                  ["VERIFY", "Verified StudyMaterial persisted in SQLite"],
                  ["REPLAN", "Missed Day 2 → Rebalanced v2, preserved 2 done tasks"],
                ].map(([stage, desc]) => (
                  <div key={stage} className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 mt-0.5 shrink-0" />
                    <div>
                      <span className="font-semibold text-indigo-300">{stage}:</span>{" "}
                      <span className="text-slate-300">{desc}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold text-white">9-Stage Autonomous Execution Loop</h2>
          <span className="text-xs text-slate-400">Every stage backed by real backend modules</span>
        </div>
        <WorkflowBanner activeStage="ACT" />
      </section>

      {/* Feature Grid */}
      <section className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
        {FEATURES.map((f) => {
          const Icon = f.icon;
          return (
            <div key={f.title} className="glass-card rounded-2xl p-6 space-y-3 hover:border-blue-400/40 transition-colors">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500/20 to-violet-500/20 border border-indigo-500/30 flex items-center justify-center">
                <Icon className="w-5 h-5 text-sky-400" />
              </div>
              <h3 className="font-semibold text-white text-base">{f.title}</h3>
              <p className="text-sm text-slate-400 leading-relaxed">{f.desc}</p>
            </div>
          );
        })}
      </section>
    </div>
  );
}
