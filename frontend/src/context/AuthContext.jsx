import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { supabase, isSupabaseClientConfigured } from "../services/supabase";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!supabase) {
      setLoading(false);
      return undefined;
    }
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session ?? null);
      setUser(data.session?.user ?? null);
      setLoading(false);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession ?? null);
      setUser(nextSession?.user ?? null);
      setLoading(false);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  const signIn = useCallback(async (email, password) => {
    if (!supabase) return { error: new Error("Supabase Auth is not configured.") };
    return supabase.auth.signInWithPassword({ email, password });
  }, []);

  const signUp = useCallback(async (email, password, fullName) => {
    if (!supabase) return { error: new Error("Supabase Auth is not configured.") };
    return supabase.auth.signUp({ email, password, options: { data: { full_name: fullName } } });
  }, []);

  const signInWithGoogle = useCallback(async () => {
    if (!supabase) return { error: new Error("Supabase Auth is not configured.") };
    return supabase.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: window.location.origin },
    });
  }, []);

  const requestPasswordReset = useCallback(async (email) => {
    if (!supabase) return { error: new Error("Supabase Auth is not configured.") };
    return supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    });
  }, []);

  const updatePassword = useCallback(async (password) => {
    if (!supabase) return { error: new Error("Supabase Auth is not configured.") };
    return supabase.auth.updateUser({ password });
  }, []);

  const signOut = useCallback(async () => {
    if (supabase) await supabase.auth.signOut();
  }, []);

  return (
    <AuthContext.Provider value={{ session, user, loading, signIn, signUp, signInWithGoogle, requestPasswordReset, updatePassword, signOut, configured: isSupabaseClientConfigured }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
