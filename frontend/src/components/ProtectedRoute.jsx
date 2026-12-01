import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { user, loading, configured } = useAuth();
  const location = useLocation();
  if (loading) return <div className="min-h-screen grid place-items-center bg-[#050814] text-slate-300">Restoring your secure session…</div>;
  if (!configured) return <Navigate to="/login?error=config" replace />;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  return children;
}
