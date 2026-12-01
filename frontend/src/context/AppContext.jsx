import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { deadlinePilotApi } from "../services/api";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [health, setHealth] = useState({ status: "loading", gemini_configured: false, gemini_model: "gemini-3.8-flash" });
  const [goals, setGoals] = useState([]);
  const [activeGoalId, setActiveGoalId] = useState(() => localStorage.getItem("dp_active_goal_id") || "");

  const refreshHealth = useCallback(async () => {
    try {
      const data = await deadlinePilotApi.health();
      setHealth(data);
    } catch {
      setHealth({ status: "offline", gemini_configured: false, gemini_model: "unknown" });
    }
  }, []);

  const refreshGoals = useCallback(async (preferredGoalId) => {
    try {
      const res = await deadlinePilotApi.getGoals();
      const list = res.goals || [];
      setGoals(list);
      const targetId = preferredGoalId || activeGoalId;
      if (targetId && list.some((g) => g.id === targetId)) {
        setActiveGoalId(targetId);
        localStorage.setItem("dp_active_goal_id", targetId);
      } else if (list.length > 0) {
        setActiveGoalId(list[0].id);
        localStorage.setItem("dp_active_goal_id", list[0].id);
      } else {
        setActiveGoalId("");
        localStorage.removeItem("dp_active_goal_id");
      }
      return list;
    } catch {
      return [];
    }
  }, [activeGoalId]);

  const selectGoal = useCallback((goalId) => {
    setActiveGoalId(goalId);
    if (goalId) {
      localStorage.setItem("dp_active_goal_id", goalId);
    } else {
      localStorage.removeItem("dp_active_goal_id");
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    refreshGoals();
  }, [refreshHealth, refreshGoals]);

  const activeGoal = goals.find((g) => g.id === activeGoalId) || null;

  return (
    <AppContext.Provider
      value={{
        health,
        goals,
        activeGoalId,
        activeGoal,
        selectGoal,
        refreshGoals,
        refreshHealth,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
