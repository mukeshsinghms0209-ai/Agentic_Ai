import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { deadlinePilotApi, extractErrorMessage } from "../services/api";
import { useAuth } from "./AuthContext";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const { user } = useAuth();
  const [health, setHealth] = useState({ status: "loading", gemini_configured: false, gemini_model: "gemini-3.5-flash-lite" });
  const [goals, setGoals] = useState([]);
  const goalStorageKey = user ? `dp_active_goal_id:${user.id}` : "dp_active_goal_id";
  const [activeGoalId, setActiveGoalId] = useState(() => localStorage.getItem(goalStorageKey) || "");
  const activeGoalIdRef = useRef(activeGoalId);
  activeGoalIdRef.current = activeGoalId;

  const refreshHealth = useCallback(async () => {
    try {
      const data = await deadlinePilotApi.health();
      if (data && typeof data === "object" && "status" in data) {
        setHealth(data);
        return data;
      } else {
        setHealth({
          status: "offline",
          gemini_configured: false,
          gemini_model: "unknown",
          error: "Invalid health payload received from backend.",
        });
        return null;
      }
    } catch (err) {
      setHealth({
        status: "offline",
        gemini_configured: false,
        gemini_model: "unknown",
        error: extractErrorMessage(err),
      });
      return null;
    }
  }, []);

  const refreshGoals = useCallback(async (preferredGoalId) => {
    try {
      const res = await deadlinePilotApi.getGoals();
      const list = Array.isArray(res?.goals) ? res.goals : [];
      setGoals(list);
      const targetId = preferredGoalId || activeGoalIdRef.current;
      if (targetId && list.some((g) => g.id === targetId)) {
        setActiveGoalId(targetId);
        localStorage.setItem(goalStorageKey, targetId);
      } else if (list.length > 0) {
        setActiveGoalId(list[0].id);
        localStorage.setItem(goalStorageKey, list[0].id);
      } else {
        setActiveGoalId("");
        localStorage.removeItem(goalStorageKey);
      }
      return list;
    } catch {
      return [];
    }
  }, [goalStorageKey]);

  const selectGoal = useCallback((goalId) => {
    setActiveGoalId(goalId);
    if (goalId) {
      localStorage.setItem(goalStorageKey, goalId);
    } else {
      localStorage.removeItem(goalStorageKey);
    }
  }, [goalStorageKey]);

  useEffect(() => {
    refreshHealth();
    refreshGoals();
  }, [refreshHealth, refreshGoals, user]);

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
