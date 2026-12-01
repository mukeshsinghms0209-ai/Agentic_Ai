import { createClient } from "@supabase/supabase-js";

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL || "";
const supabasePublishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY || "";

export const isSupabaseClientConfigured = Boolean(
  supabaseUrl &&
    supabasePublishableKey &&
    !supabaseUrl.includes("your-project-ref") &&
    !supabasePublishableKey.includes("your_supabase_publishable_key")
);

export const supabase = isSupabaseClientConfigured
  ? createClient(supabaseUrl, supabasePublishableKey)
  : null;
