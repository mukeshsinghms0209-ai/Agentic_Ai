import React, { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Eye, EyeOff, KeyRound, LockKeyhole, Mail, Rocket } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function PasswordResetPage({ mode }) {
  const isReset = mode === "reset";
  const { configured, loading, user, requestPasswordReset, updatePassword } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isReset && !loading && !user) {
    return <Navigate to="/login" replace />;
  }

  const submit = async (event) => {
    event.preventDefault();
    setError(""); setMessage("");
    if (isReset && password.length < 8) return setError("Your new password must be at least 8 characters.");
    if (!isReset && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return setError("Enter a valid email address.");
    setSubmitting(true);
    const { error: authError } = isReset ? await updatePassword(password) : await requestPasswordReset(email.trim());
    setSubmitting(false);
    if (authError) return setError(authError.message);
    if (isReset) {
      setMessage("Password updated. You can continue to your dashboard.");
      setTimeout(() => navigate("/dashboard", { replace: true }), 900);
    } else {
      setMessage("If an account exists for that email, a password-reset link has been sent.");
    }
  };

  return <main className="min-h-screen grid place-items-center bg-[#050814] px-5 text-slate-100 bg-[radial-gradient(circle_at_20%_20%,rgba(59,130,246,.24),transparent_32%),radial-gradient(circle_at_80%_75%,rgba(124,58,237,.20),transparent_36%)]">
    <section className="w-full max-w-md glass-card glow-border rounded-3xl p-7 sm:p-9">
      <div className="flex items-center gap-2 font-bold"><Rocket className="text-sky-300"/> DeadlinePilot AI</div>
      <div className="mt-8 grid h-12 w-12 place-items-center rounded-2xl bg-indigo-500/15 text-indigo-200"><KeyRound /></div>
      <p className="mt-5 text-sm text-indigo-300">ACCOUNT RECOVERY</p><h1 className="mt-1 text-3xl font-bold">{isReset ? "Choose a new password" : "Reset your password"}</h1>
      <p className="mt-2 text-sm text-slate-400">{isReset ? "Use a new password that you do not use elsewhere." : "We’ll send a secure recovery link to your email."}</p>
      {!configured && <div className="mt-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-100">Supabase Auth is not configured in this frontend environment.</div>}
      {error && <div role="alert" className="mt-5 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-100">{error}</div>}{message && <div className="mt-5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-100">{message}</div>}
      <form onSubmit={submit} className="mt-6 space-y-4">{isReset ? <label className="block text-sm text-slate-300">New password<div className="relative mt-1"><LockKeyhole className="absolute left-3 top-3 w-4 h-4 text-slate-500"/><input type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" className="w-full rounded-xl bg-slate-950/70 border border-indigo-500/25 py-2.5 pl-10 pr-11 outline-none focus:border-sky-400" placeholder="At least 8 characters"/><button type="button" className="absolute right-3 top-2.5 text-slate-400" onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff className="w-5 h-5"/> : <Eye className="w-5 h-5"/>}</button></div></label> : <label className="block text-sm text-slate-300">Email<div className="relative mt-1"><Mail className="absolute left-3 top-3 w-4 h-4 text-slate-500"/><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" className="w-full rounded-xl bg-slate-950/70 border border-indigo-500/25 py-2.5 pl-10 pr-3 outline-none focus:border-sky-400" placeholder="you@example.com"/></div></label>}<button disabled={submitting || !configured} className="w-full rounded-xl bg-gradient-to-r from-blue-500 to-violet-600 py-3 font-semibold disabled:opacity-50">{submitting ? "Please wait…" : isReset ? "Update password" : "Send reset link"}</button></form>
      <p className="mt-6 text-center text-sm text-slate-400"><Link to="/login" className="text-sky-300 hover:text-sky-200">Back to sign in</Link></p>
    </section>
  </main>;
}
