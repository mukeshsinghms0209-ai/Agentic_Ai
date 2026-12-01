import React, { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, LockKeyhole, Mail, Rocket, UserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function AuthPage({ mode }) {
  const isSignup = mode === "signup";
  const { user, loading, configured, signIn, signUp, signInWithGoogle } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [showPassword, setShowPassword] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) return <Navigate to={location.state?.from?.pathname || "/dashboard"} replace />;
  const setField = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault(); setError(""); setMessage("");
    if (isSignup && form.name.trim().length < 2) return setError("Enter your name (at least 2 characters).");
    if (!emailPattern.test(form.email)) return setError("Enter a valid email address.");
    if (form.password.length < 8) return setError("Your password must be at least 8 characters.");
    setSubmitting(true);
    const { data, error: authError } = isSignup
      ? await signUp(form.email.trim(), form.password, form.name.trim())
      : await signIn(form.email.trim(), form.password);
    setSubmitting(false);
    if (authError) return setError(authError.message);
    if (isSignup && !data.session) return setMessage("Account created. Check your email to confirm your account, then sign in.");
    navigate(location.state?.from?.pathname || "/dashboard", { replace: true });
  };

  const google = async () => {
    setError(""); setSubmitting(true);
    const { error: authError } = await signInWithGoogle();
    setSubmitting(false);
    if (authError) setError(authError.message.includes("provider") ? "Google Sign-In is not enabled in this Supabase project yet." : authError.message);
  };

  return <main className="min-h-screen bg-[#050814] text-slate-100 grid lg:grid-cols-2">
    <section className="hidden lg:flex flex-col justify-between p-12 bg-[radial-gradient(circle_at_20%_20%,rgba(59,130,246,.28),transparent_32%),radial-gradient(circle_at_80%_70%,rgba(124,58,237,.24),transparent_36%)] border-r border-indigo-500/15">
      <div className="flex items-center gap-3 font-bold"><span className="grid place-items-center w-11 h-11 rounded-xl bg-gradient-to-br from-blue-500 to-violet-600"><Rocket /></span> DeadlinePilot AI</div>
      <div><p className="text-blue-300 font-medium">AUTONOMOUS STUDY OPERATING SYSTEM</p><h1 className="text-5xl font-bold leading-tight mt-4">Your goals deserve a plan that keeps up.</h1><p className="mt-5 max-w-lg text-slate-300 text-lg">Plan, verify, adapt, and finish—without losing your focus or your progress.</p></div>
      <p className="text-sm text-slate-400">Secure, private workspaces powered by Supabase Authentication.</p>
    </section>
    <section className="flex items-center justify-center p-5 sm:p-10"><div className="w-full max-w-md glass-card glow-border rounded-3xl p-7 sm:p-9">
      <div className="lg:hidden flex items-center gap-2 font-bold mb-8"><Rocket className="text-sky-300" /> DeadlinePilot AI</div>
      <p className="text-sm text-indigo-300">WELCOME {isSignup ? "TO THE CREW" : "BACK"}</p><h2 className="text-3xl font-bold mt-2">{isSignup ? "Create your workspace" : "Sign in to continue"}</h2><p className="text-sm text-slate-400 mt-2">{isSignup ? "Start building momentum on your academic goals." : "Your plans and agent activity are waiting."}</p>
      {!configured && <div className="mt-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-100">Supabase Auth needs `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` in the frontend environment.</div>}
      {error && <div role="alert" className="mt-5 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-100">{error}</div>}{message && <div className="mt-5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-100">{message}</div>}
      <form className="mt-6 space-y-4" onSubmit={submit}>{isSignup && <label className="block text-sm text-slate-300">Name<div className="relative mt-1"><UserRound className="absolute left-3 top-3 w-4 h-4 text-slate-500"/><input value={form.name} onChange={setField("name")} className="w-full rounded-xl bg-slate-950/70 border border-indigo-500/25 py-2.5 pl-10 pr-3 outline-none focus:border-sky-400" placeholder="Your name" autoComplete="name" /></div></label>}<label className="block text-sm text-slate-300">Email<div className="relative mt-1"><Mail className="absolute left-3 top-3 w-4 h-4 text-slate-500"/><input type="email" value={form.email} onChange={setField("email")} className="w-full rounded-xl bg-slate-950/70 border border-indigo-500/25 py-2.5 pl-10 pr-3 outline-none focus:border-sky-400" placeholder="you@example.com" autoComplete="email" /></div></label><label className="block text-sm text-slate-300">Password<div className="relative mt-1"><LockKeyhole className="absolute left-3 top-3 w-4 h-4 text-slate-500"/><input type={showPassword ? "text" : "password"} value={form.password} onChange={setField("password")} className="w-full rounded-xl bg-slate-950/70 border border-indigo-500/25 py-2.5 pl-10 pr-11 outline-none focus:border-sky-400" placeholder="At least 8 characters" autoComplete={isSignup ? "new-password" : "current-password"}/><button type="button" onClick={() => setShowPassword(!showPassword)} className="absolute right-3 top-2.5 text-slate-400 hover:text-white" aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff className="w-5 h-5"/> : <Eye className="w-5 h-5"/>}</button></div></label>{!isSignup && <div className="text-right"><Link to="/forgot-password" className="text-xs text-sky-300 hover:text-sky-200">Forgot password?</Link></div>}<button disabled={submitting || !configured} className="w-full rounded-xl bg-gradient-to-r from-blue-500 to-violet-600 py-3 font-semibold disabled:opacity-50">{submitting ? "Please wait…" : isSignup ? "Create account" : "Sign in"}</button></form>
      <div className="my-5 flex items-center gap-3 text-xs text-slate-500"><span className="h-px flex-1 bg-slate-700"/>OR<span className="h-px flex-1 bg-slate-700"/></div><button type="button" disabled={submitting || !configured} onClick={google} className="w-full rounded-xl border border-slate-600 py-2.5 text-sm hover:bg-white/5 disabled:opacity-50">Continue with Google</button>
      <p className="mt-6 text-center text-sm text-slate-400">{isSignup ? "Already have an account?" : "New to DeadlinePilot?"} <Link className="text-sky-300 hover:text-sky-200" to={isSignup ? "/login" : "/signup"}>{isSignup ? "Sign in" : "Create account"}</Link></p>
    </div></section></main>;
}
