# Deployment Guide — Render (Backend) + Vercel (Frontend)

DeadlinePilot AI is ready for split cloud deployment (**Render** for the FastAPI backend + **Vercel** for the React frontend) as well as unified Docker deployment.

---

## 1. Deploy Backend on Render

### Option A: Render Blueprint (`render.yaml`)
1. Push your repository to GitHub.
2. In Render Dashboard, choose **New → Blueprint** and select `mukeshsinghms0209-ai/Agentic_Ai`.
3. Render automatically reads [render.yaml](render.yaml) (`rootDir: backend`, `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`).
4. Set the prompted secret environment variables:
   - `GEMINI_API_KEY`: Your Google Gemini API key
   - `SUPABASE_URL`: `https://gxlmjfpzqjoijjgklxbq.supabase.co`
   - `SUPABASE_PUBLISHABLE_KEY`: Your Supabase publishable key
5. After deploy finishes, verify `https://<your-render-service>.onrender.com/health` returns `"status": "ok"`.

### Option B: Manual Render Web Service
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/health`
- **Environment Variables**:
  - `GEMINI_API_KEY`
  - `GEMINI_MODEL=gemini-3.5-flash-lite`
  - `APP_ENV=production`
  - `CORS_ORIGINS=*` (or your exact Vercel URL `https://<your-app>.vercel.app`)
  - `SUPABASE_URL`
  - `SUPABASE_PUBLISHABLE_KEY`

---

## 2. Deploy Frontend on Vercel

1. In Vercel Dashboard, choose **Add New → Project** and import `mukeshsinghms0209-ai/Agentic_Ai`.
2. Either keep **Root Directory** as `.` (uses root [vercel.json](vercel.json)) **or** set **Root Directory** to `frontend` (uses [frontend/vercel.json](frontend/vercel.json)). Both include SPA rewrites so React Router routes (`/dashboard`, `/planner`, `/login`, etc.) never 404 on refresh.
3. Add these **Environment Variables** in Vercel:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com` *(no trailing slash needed, and trailing slashes are stripped safely)*
   - `VITE_SUPABASE_URL` = `https://gxlmjfpzqjoijjgklxbq.supabase.co`
   - `VITE_SUPABASE_PUBLISHABLE_KEY` = Your Supabase publishable key
4. Click **Deploy**.

---

## 3. Configure Supabase Auth URLs

In your Supabase Dashboard (**Authentication → URL Configuration**):
- **Site URL**: `https://<your-vercel-app>.vercel.app`
- **Redirect URLs**:
  - `https://<your-vercel-app>.vercel.app/**`
  - `http://localhost:5173/**` *(for local development)*

---

## 4. Optional: Tighten CORS for Production

Once your Vercel domain is live, you may optionally set `CORS_ORIGINS` on Render to your exact Vercel URL (e.g., `https://deadlinepilot-ai.vercel.app`). Leaving `CORS_ORIGINS=*` enables `allow_origin_regex="https?://.*"` so both Vercel preview deployments and production URLs work cleanly with `Authorization: Bearer` tokens.
