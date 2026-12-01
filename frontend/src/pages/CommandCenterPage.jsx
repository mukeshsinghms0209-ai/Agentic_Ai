import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bot,
  Send,
  Sparkles,
  User as UserIcon,
  Wand2,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import WorkflowBanner from "../components/WorkflowBanner";
import StatusBadge from "../components/StatusBadge";

const EXAMPLE_COMMANDS = [
  "I have a Python examination in 5 days. I can study 3 hours daily. I need to complete loops, functions, lists, dictionaries and practice questions. I am weak in functions.",
  "I have a Data Structures midterm in 7 days and can study 2.5 hours per day. I need arrays, linked lists, stacks, queues, trees, and mock tests. I struggle with recursion and trees.",
  "I could not study yesterday because I had college work.",
];

export default function CommandCenterPage() {
  const navigate = useNavigate();
  const { activeGoalId, refreshGoals, selectGoal } = useApp();
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hello! I am DeadlinePilot AI. Describe your academic goal, exam deadline, daily hours, topics, and weak areas — I will perceive constraints, generate a dependency-aware plan, and execute tools once you approve.",
    },
  ]);
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("PERCEIVE");
  const [latestPlan, setLatestPlan] = useState(null);
  const [error, setError] = useState("");

  const handleSend = async (customText) => {
    const text = (customText ?? input).trim();
    if (!text || loading) return;

    setError("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    if (!customText) setInput("");
    setLoading(true);
    setStage("REASON");

    try {
      const res = await deadlinePilotApi.chat({
        message: text,
        goal_id: activeGoalId || null,
        conversation_history: messages,
      });

      if (res.plan) {
        setStage("PLAN");
        setLatestPlan(res.plan);
        await refreshGoals(res.plan.goal.id);
        selectGoal(res.plan.goal.id);
      } else if (res.replan) {
        setStage("REPLAN");
        await refreshGoals(res.replan.goal.id);
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          clarificationQuestions: res.clarification_questions || [],
          planGoalId: res.plan?.goal?.id,
        },
      ]);
    } catch (err) {
      const msg = extractErrorMessage(err);
      setError(msg);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${msg}`, isError: true },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleDirectPlan = async () => {
    const text = input.trim() || EXAMPLE_COMMANDS[0];
    setError("");
    setLoading(true);
    setStage("PLAN");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    if (input.trim()) setInput("");

    try {
      const plan = await deadlinePilotApi.plan({ instruction: text });
      setLatestPlan(plan);
      await refreshGoals(plan.goal.id);
      selectGoal(plan.goal.id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Plan generated for "${plan.goal.title}" with ${plan.tasks.length} tasks (${plan.goal.total_estimated_hours}h total). Ready for your review and approval in Smart Planner.`,
          clarificationQuestions: plan.goal.clarification_questions || [],
          planGoalId: plan.goal.id,
        },
      ]);
    } catch (err) {
      const msg = extractErrorMessage(err);
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">AI Command Center</h1>
          <p className="text-sm text-slate-400">Natural-language goal perception, clarification, and autonomous orchestration</p>
        </div>
      </div>

      <WorkflowBanner activeStage={stage} />

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Conversation & Input */}
        <div className="lg:col-span-7 glass-card rounded-2xl p-5 flex flex-col h-[560px]">
          <div className="flex-1 overflow-y-auto space-y-4 pr-1">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                {m.role === "assistant" && (
                  <div className="w-8 h-8 rounded-lg bg-indigo-600/30 border border-indigo-400/30 flex items-center justify-center shrink-0">
                    <Bot className="w-4 h-4 text-sky-300" />
                  </div>
                )}
                <div
                  className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm space-y-2 ${
                    m.role === "user"
                      ? "bg-blue-600 text-white"
                      : m.isError
                      ? "bg-rose-500/15 border border-rose-500/30 text-rose-200"
                      : "bg-navy-800/80 border border-slate-700/60 text-slate-200"
                  }`}
                >
                  <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                  {m.clarificationQuestions?.length > 0 && (
                    <div className="pt-2 border-t border-slate-700/60 space-y-1">
                      <div className="text-xs font-semibold text-amber-300">Clarifications Needed:</div>
                      {m.clarificationQuestions.map((q, qi) => (
                        <div key={qi} className="text-xs text-slate-300">• {q}</div>
                      ))}
                    </div>
                  )}
                  {m.planGoalId && (
                    <button
                      onClick={() => navigate("/planner")}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300 hover:text-sky-200 pt-1"
                    >
                      Review & Approve Plan in Smart Planner <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
                {m.role === "user" && (
                  <div className="w-8 h-8 rounded-lg bg-blue-600/30 border border-blue-400/30 flex items-center justify-center shrink-0">
                    <UserIcon className="w-4 h-4 text-blue-200" />
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <div className="text-xs text-sky-300 flex items-center gap-2 px-2">
                <Sparkles className="w-3.5 h-3.5 animate-spin" />
                Gemini orchestrator analyzing instruction and building structured plan...
              </div>
            )}
          </div>

          {error && (
            <div className="mt-2 p-2.5 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="pt-4 mt-2 border-t border-indigo-500/15 space-y-3">
            <textarea
              rows={3}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Describe your exam or project goal, deadline, available daily hours, and weak areas..."
              className="w-full bg-navy-900/90 border border-indigo-500/25 rounded-xl p-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-400 resize-none"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <button
                onClick={handleDirectPlan}
                disabled={loading}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-violet-600/25 hover:bg-violet-600/35 border border-violet-500/40 text-xs font-semibold text-violet-200 disabled:opacity-50"
              >
                <Wand2 className="w-3.5 h-3.5" />
                Generate Plan Directly
              </button>
              <button
                onClick={() => handleSend()}
                disabled={loading || !input.trim()}
                className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-xs font-semibold text-white disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                Send to Agent
              </button>
            </div>
          </div>
        </div>

        {/* Example Prompts & Latest Plan Snapshot */}
        <div className="lg:col-span-5 space-y-5">
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h2 className="font-semibold text-white text-sm">Hackathon Demo Commands</h2>
            <div className="space-y-2">
              {EXAMPLE_COMMANDS.map((cmd, idx) => (
                <button
                  key={idx}
                  onClick={() => setInput(cmd)}
                  className="w-full text-left p-3 rounded-xl bg-navy-800/70 hover:bg-navy-700/80 border border-indigo-500/20 text-xs text-slate-300 transition-colors"
                >
                  {cmd}
                </button>
              ))}
            </div>
          </div>

          {latestPlan && (
            <div className="glass-card rounded-2xl p-5 space-y-3 border-blue-500/35">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-white text-sm">Generated Plan Ready</h2>
                <StatusBadge value={latestPlan.goal.status} />
              </div>
              <div className="text-xs text-slate-300 space-y-1">
                <div><strong>Goal:</strong> {latestPlan.goal.title}</div>
                <div><strong>Deadline:</strong> {latestPlan.goal.deadline} ({latestPlan.goal.available_hours_per_day}h/day)</div>
                <div><strong>Tasks:</strong> {latestPlan.tasks.length} tasks ({latestPlan.goal.total_estimated_hours}h total)</div>
                <div><strong>Weak Areas:</strong> {latestPlan.goal.weak_areas?.join(", ") || "None"}</div>
              </div>
              <button
                onClick={() => navigate("/planner")}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 text-xs font-semibold text-white flex items-center justify-center gap-2"
              >
                Inspect, Edit & Approve Plan <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
