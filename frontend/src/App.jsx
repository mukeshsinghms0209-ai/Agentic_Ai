import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AppLayout from "./layouts/AppLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import AuthPage from "./pages/AuthPage";
import PasswordResetPage from "./pages/PasswordResetPage";
import LandingPage from "./pages/LandingPage";
import DashboardPage from "./pages/DashboardPage";
import CommandCenterPage from "./pages/CommandCenterPage";
import SmartPlannerPage from "./pages/SmartPlannerPage";
import TasksPage from "./pages/TasksPage";
import ActivityCenterPage from "./pages/ActivityCenterPage";
import StudyAssistantPage from "./pages/StudyAssistantPage";
import ReplanningCenterPage from "./pages/ReplanningCenterPage";
import HistoryMemoryPage from "./pages/HistoryMemoryPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/signup" element={<AuthPage mode="signup" />} />
          <Route path="/forgot-password" element={<PasswordResetPage mode="forgot" />} />
          <Route path="/reset-password" element={<PasswordResetPage mode="reset" />} />
          <Route element={<ProtectedRoute><AppProvider><AppLayout /></AppProvider></ProtectedRoute>}>
            <Route path="/" element={<LandingPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/command-center" element={<CommandCenterPage />} />
            <Route path="/planner" element={<SmartPlannerPage />} />
            <Route path="/tasks" element={<TasksPage />} />
            <Route path="/activity" element={<ActivityCenterPage />} />
            <Route path="/study" element={<StudyAssistantPage />} />
            <Route path="/replan" element={<ReplanningCenterPage />} />
            <Route path="/history" element={<HistoryMemoryPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
