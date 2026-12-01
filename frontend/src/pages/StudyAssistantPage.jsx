import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, CheckCircle2, HelpCircle, Sparkles } from "lucide-react";
import { useApp } from "../context/AppContext";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";

export default function StudyAssistantPage() {
  const { activeGoalId, activeGoal } = useApp();
  const [topic, setTopic] = useState("Python Functions");
  const [mode, setMode] = useState("notes");
  const [focusWeak, setFocusWeak] = useState(true);
  const [materials, setMaterials] = useState([]);
  const [activeQuiz, setActiveQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [evaluation, setEvaluation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadStudyAssets = useCallback(async () => {
    try {
      const [mRes, qRes] = await Promise.all([
        deadlinePilotApi.getStudyMaterials(activeGoalId || null),
        deadlinePilotApi.getQuizzes(activeGoalId || null),
      ]);
      setMaterials(mRes.materials || []);
      if ((qRes.quizzes || []).length > 0 && !activeQuiz) {
        const latest = qRes.quizzes[0];
        setActiveQuiz({ quiz_id: latest.id, topic: latest.topic, questions: latest.questions });
        if (latest.status === "EVALUATED") {
          setEvaluation(latest.evaluation);
        }
      }
    } catch {
      // ignore initial load error
    }
  }, [activeGoalId, activeQuiz]);

  useEffect(() => {
    loadStudyAssets();
    if (activeGoal?.weak_areas?.length) {
      setTopic(activeGoal.weak_areas[0]);
    }
  }, [activeGoal, loadStudyAssets]);

  const handleGenerateMaterial = async () => {
    if (!topic.trim()) return;
    setLoading(true);
    setError("");
    try {
      await deadlinePilotApi.generateStudyNotes({
        topic: topic.trim(),
        goal_id: activeGoalId || null,
        focus_weak_area: focusWeak,
        mode,
      });
      await loadStudyAssets();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateQuiz = async () => {
    if (!topic.trim()) return;
    setLoading(true);
    setError("");
    setEvaluation(null);
    setAnswers({});
    try {
      const quiz = await deadlinePilotApi.generateQuiz({
        topic: topic.trim(),
        goal_id: activeGoalId || null,
        num_questions: 4,
        difficulty: "intermediate",
      });
      setActiveQuiz(quiz);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleEvaluateQuiz = async () => {
    if (!activeQuiz?.quiz_id) return;
    setLoading(true);
    setError("");
    try {
      const res = await deadlinePilotApi.evaluateQuiz({
        quiz_id: activeQuiz.quiz_id,
        answers,
      });
      setEvaluation(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-white">AI Study Assistant</h1>
        <p className="text-sm text-slate-400">
          Topic explanations, exam notes, practice problems, and interactive quiz evaluation backed by Gemini & SQLite
        </p>
      </div>

      {/* Controls */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="grid md:grid-cols-12 gap-3 items-center">
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Enter topic (e.g., Python Functions, Recursion, Dictionaries)"
            className="md:col-span-5 bg-navy-900 border border-indigo-500/25 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-blue-400"
          />
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="md:col-span-3 bg-navy-900 border border-indigo-500/25 rounded-xl px-3 py-2.5 text-sm text-slate-200"
          >
            <option value="notes">Study Notes</option>
            <option value="explanation">Topic Explanation</option>
            <option value="practice_questions">Practice Questions</option>
          </select>
          <label className="md:col-span-2 flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={focusWeak}
              onChange={(e) => setFocusWeak(e.target.checked)}
              className="rounded border-slate-600"
            />
            Weak-area focus
          </label>
          <div className="md:col-span-2 flex gap-2">
            <button
              onClick={handleGenerateMaterial}
              disabled={loading}
              className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 text-xs font-semibold text-white disabled:opacity-50"
            >
              Generate
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-slate-800">
          <span className="text-xs text-slate-400">Test your mastery with an interactive quiz:</span>
          <button
            onClick={handleGenerateQuiz}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600/25 hover:bg-indigo-600/35 border border-indigo-500/40 text-xs font-semibold text-indigo-200"
          >
            <HelpCircle className="w-3.5 h-3.5" /> Generate Interactive Quiz
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-200">{error}</div>
        )}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Saved Study Materials */}
        <div className="lg:col-span-7 space-y-4">
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-sky-400" />
            <h2 className="font-semibold text-white">Generated Study Materials ({materials.length})</h2>
          </div>

          {materials.length === 0 ? (
            <div className="glass-card rounded-2xl p-6 text-xs text-slate-400">
              No study materials generated yet. Generate notes above or execute AI tasks from Smart Planner.
            </div>
          ) : (
            materials.map((m) => (
              <div key={m.id} className="glass-card rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="font-semibold text-white text-sm">{m.topic}</div>
                  <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    {m.material_type}
                  </span>
                </div>
                <pre className="whitespace-pre-wrap font-sans text-xs text-slate-200 leading-relaxed bg-navy-900/60 border border-slate-800 rounded-xl p-4 max-h-96 overflow-y-auto">
                  {m.content_markdown}
                </pre>
              </div>
            ))
          )}
        </div>

        {/* Interactive Quiz */}
        <div className="lg:col-span-5 space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-violet-400" />
            <h2 className="font-semibold text-white">Interactive Quiz</h2>
          </div>

          {!activeQuiz ? (
            <div className="glass-card rounded-2xl p-6 text-xs text-slate-400">
              Click “Generate Interactive Quiz” to test your understanding of any topic.
            </div>
          ) : (
            <div className="glass-card rounded-2xl p-5 space-y-4">
              <div className="text-sm font-semibold text-white">{activeQuiz.topic}</div>

              <div className="space-y-4">
                {(activeQuiz.questions || []).map((q, idx) => (
                  <div key={q.id || idx} className="p-3.5 rounded-xl bg-navy-900/70 border border-slate-800 space-y-2">
                    <div className="text-xs font-medium text-slate-100">
                      {idx + 1}. {q.question}
                    </div>
                    <div className="space-y-1.5">
                      {(q.options || []).map((opt) => (
                        <label
                          key={opt}
                          className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer hover:text-white"
                        >
                          <input
                            type="radio"
                            name={`quiz_${q.id}`}
                            checked={answers[q.id] === opt}
                            onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                          />
                          <span>{opt}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              <button
                onClick={handleEvaluateQuiz}
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white"
              >
                Submit & Evaluate Answers
              </button>

              {evaluation && (
                <div className="p-4 rounded-xl bg-indigo-500/15 border border-indigo-400/30 space-y-2">
                  <div className="flex items-center justify-between text-sm font-bold text-white">
                    <span className="flex items-center gap-1.5">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Score: {evaluation.score}/{evaluation.max_score}
                    </span>
                    <span className="text-sky-300">{evaluation.percentage}%</span>
                  </div>
                  <p className="text-xs text-slate-300">{evaluation.recommendation}</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
