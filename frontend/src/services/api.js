import axios from "axios";
import { supabase } from "./supabase";

export function normalizeApiBaseUrl(url) {
  let cleaned = String(url || "").trim().replace(/\/+$/, "");
  if (cleaned && !/^https?:\/\//i.test(cleaned)) {
    cleaned = `https://${cleaned}`;
  }
  return cleaned;
}

export function getActiveApiBaseUrl() {
  const envUrl = normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL || "");
  if (envUrl) return envUrl;
  if (typeof window !== "undefined") {
    return normalizeApiBaseUrl(window.localStorage.getItem("dp_api_base_url") || "");
  }
  return "";
}

export function setRuntimeApiBaseUrl(url) {
  const normalized = normalizeApiBaseUrl(url);
  if (typeof window !== "undefined") {
    if (normalized) {
      window.localStorage.setItem("dp_api_base_url", normalized);
    } else {
      window.localStorage.removeItem("dp_api_base_url");
    }
  }
  api.defaults.baseURL = normalized;
  return normalized;
}

const rawBaseUrl = getActiveApiBaseUrl();

export const hasExplicitApiBase = Boolean(rawBaseUrl);

const api = axios.create({
  baseURL: rawBaseUrl,
  timeout: 120000,
});

api.interceptors.request.use(async (config) => {
  if (supabase) {
    const { data } = await supabase.auth.getSession();
    if (data.session?.access_token) config.headers.Authorization = `Bearer ${data.session.access_token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => {
    const contentType = String(response.headers?.["content-type"] || "").toLowerCase();
    if (
      typeof response.data === "string" &&
      (contentType.includes("text/html") || response.data.trimStart().startsWith("<"))
    ) {
      return Promise.reject(
        new Error(
          "Backend API returned HTML instead of JSON. On Vercel, set VITE_API_BASE_URL to your live Render backend URL (e.g. https://your-service.onrender.com) and redeploy."
        )
      );
    }
    return response;
  },
  (error) => Promise.reject(error)
);

export function extractErrorMessage(err) {
  if (err?.response?.data?.detail) {
    return typeof err.response.data.detail === "string"
      ? err.response.data.detail
      : JSON.stringify(err.response.data.detail);
  }
  if (err?.response?.data?.error) {
    return err.response.data.error;
  }
  return err?.message || "Unexpected request error";
}

export const deadlinePilotApi = {
  health: () => api.get("/health").then((r) => r.data),

  // Dashboard & Core
  getDashboardMetrics: () => api.get("/api/dashboard/metrics").then((r) => r.data),
  getGoals: (status) => api.get("/api/goals", { params: status ? { status } : {} }).then((r) => r.data),
  createGoal: (payload) => api.post("/api/goals", payload).then((r) => r.data),
  getTasks: (params = {}) => api.get("/api/tasks", { params }).then((r) => r.data),
  createTask: (payload) => api.post("/api/tasks", payload).then((r) => r.data),
  updateTask: (taskId, payload) => api.patch(`/api/tasks/${taskId}`, payload).then((r) => r.data),
  getSchedule: (goalId, includeInactive = false) =>
    api.get("/api/schedule", { params: { goal_id: goalId, include_inactive: includeInactive } }).then((r) => r.data),
  getHistory: (goalId) => api.get("/api/history", { params: goalId ? { goal_id: goalId } : {} }).then((r) => r.data),

  // Agent Orchestrator
  chat: (payload) => api.post("/api/agent/chat", payload).then((r) => r.data),
  plan: (payload) => api.post("/api/agent/plan", payload).then((r) => r.data),
  approve: (payload) => api.post("/api/agent/approve", payload).then((r) => r.data),
  execute: (payload) => api.post("/api/agent/execute", payload).then((r) => r.data),
  pause: (payload) => api.post("/api/agent/pause", payload).then((r) => r.data),
  resume: (payload) => api.post("/api/agent/resume", payload).then((r) => r.data),
  stop: (payload) => api.post("/api/agent/stop", payload).then((r) => r.data),
  replan: (payload) => api.post("/api/agent/replan", payload).then((r) => r.data),
  getActivity: (goalId, limit = 80) =>
    api.get("/api/agent/activity", { params: { ...(goalId ? { goal_id: goalId } : {}), limit } }).then((r) => r.data),

  // Study Assistant
  generateStudyNotes: (payload) => api.post("/api/study/notes", payload).then((r) => r.data),
  generateQuiz: (payload) => api.post("/api/study/quiz", payload).then((r) => r.data),
  evaluateQuiz: (payload) => api.post("/api/study/evaluate", payload).then((r) => r.data),
  getStudyMaterials: (goalId) =>
    api.get("/api/study/materials", { params: goalId ? { goal_id: goalId } : {} }).then((r) => r.data),
  getQuizzes: (goalId) =>
    api.get("/api/study/quizzes", { params: goalId ? { goal_id: goalId } : {} }).then((r) => r.data),
};
