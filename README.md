# DeadlinePilot AI — Autonomous Task Agents

**Team:** NeuroNova  
**Hackathon:** Build to Ship – Series 2 (Theme 1: Autonomous Task Agents)  
**Tagline:** *Your Goals. Our Intelligence. Your Success.*

DeadlinePilot AI is an autonomous student productivity agent that converts natural-language academic goals into dependency-aware plans, waits for human approval, executes real Python tools via **Google Gemini Function Calling**, verifies persisted database outputs, and automatically replans around missed study sessions while preserving completed work.

---

## Core Agentic Workflow

```text
PERCEIVE → REASON → PLAN → APPROVE → ACT → OBSERVE → VERIFY → REPLAN → COMPLETE
```

1. **Perceive & Reason (`GoalUnderstandingAgent`)**: Extracts goal, deadline, daily hours, topics, weak areas, constraints, and clarifications from natural language.
2. **Plan (`PlannerAgent`)**: Creates a dependency-aware task breakdown fitted to the student's time budget plus a daily schedule (`PENDING_APPROVAL`).
3. **Human Approval**: Students edit tasks, priorities, or daily hours in **Smart Planner** before approving. Execution is blocked until approval.
4. **Act, Observe & Verify (`ExecutionEngineAgent`)**: Uses **Gemini Function Calling** (`google-genai`) to select tools from a 30-tool Python registry, validates Pydantic arguments, prevents duplicate execution, verifies persisted outputs in SQLite, and separates AI action completion from student-confirmed mastery.
5. **Autonomous Replanning (`ReplanningAgent`)**: Detects missed days/delays, preserves completed tasks (`is_preserved=True`), reprioritizes weak topics, generates a new schedule version (`plan_version + 1`), and displays **OLD PLAN vs NEW PLAN**.
6. **Memory (`MemoryManager`)**: Persists student preferences, weak areas, and constraints across restarts.

---

## Tech Stack

- **Backend**: Python 3.13, FastAPI, SQLAlchemy (SQLite), Pydantic v2, Official `google-genai` SDK (Gemini Function Calling)
- **Frontend**: React 18, Vite, Tailwind CSS, React Router, Lucide React, Axios, Recharts
- **Database**: 12 SQLite tables (`users`, `goals`, `tasks`, `task_dependencies`, `schedules`, `agent_runs`, `agent_activity`, `tool_executions`, `user_memory`, `replanning_history`, `study_materials`, `quiz_results`)

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan, CORS, error handling
│   │   ├── config.py            # Environment settings (GEMINI_MODEL, limits)
│   │   ├── database.py          # SQLAlchemy engine & SQLite initialization
│   │   ├── models/              # 12 normalized database tables
│   │   ├── schemas/             # Pydantic request/response contracts
│   │   ├── api/                 # Agent, Workspace, and Study API routes
│   │   ├── agents/              # Central Orchestrator + 6 specialized modules
│   │   ├── tools/               # 30 validated Python tools + Gemini registry
│   │   ├── services/            # GeminiClientService + ActivityLogger
│   │   └── utils/               # JSON & model serializers
│   ├── tests/                   # End-to-end pytest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/               # All 9 UI screens
│   │   ├── components/          # StatusBadge, WorkflowBanner
│   │   ├── layouts/             # Dark navy SaaS sidebar shell
│   │   ├── context/             # Global active goal & health context
│   │   └── services/            # Axios API client
│   ├── package.json
│   └── vite.config.js
├── ARCHITECTURE.md
├── DEMO_SCRIPT.md
└── README.md
```

---

## Installation & Setup

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Configure `backend/.env` (copy from `backend/.env.example`):

```env
GEMINI_API_KEY=your_real_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash
DATABASE_URL=sqlite:///./deadlinepilot.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Start the FastAPI backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Unified Production Run & Cloud Deployment

DeadlinePilot AI's FastAPI backend automatically serves the built React SPA (`frontend/dist`) on the same port as the API, making local demos and cloud deployment single-process and CORS-free.

### Option A: One-Command Local Launch (Windows)

```powershell
.\start.ps1
```

Then open **http://127.0.0.1:8000** in your browser.

### Option B: Docker Deployment (Any Cloud / VPS)

```bash
docker build -t deadlinepilot-ai .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key -e GEMINI_MODEL=gemini-3.8-flash deadlinepilot-ai
```

### Option C: Split Cloud Deployment (Render Backend + Vercel Frontend)

See the full step-by-step guide in [DEPLOYMENT.md](DEPLOYMENT.md):
- **Render (Backend)**: Uses [render.yaml](render.yaml) (`rootDir: backend`, `/health` check, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
- **Vercel (Frontend)**: Uses [vercel.json](vercel.json) and [frontend/vercel.json](frontend/vercel.json) with SPA rewrites and `VITE_API_BASE_URL` pointing to your Render URL.

---

## Running Tests

```bash
cd backend
pytest -v
```

Build frontend production bundle:

```bash
cd frontend
npm run build
```

---

## API Endpoints Summary

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Backend, SQLite, and Gemini configuration health check |
| `POST /api/agent/chat` | Conversational perception, intent routing, and plan/replan triggers |
| `POST /api/agent/plan` | Generate structured, dependency-aware plan (`PENDING_APPROVAL`) |
| `POST /api/agent/approve` | Apply student edits and approve plan + lock daily schedule |
| `POST /api/agent/execute` | Run autonomous execution loop with Gemini Function Calling & DB verification |
| `POST /api/agent/pause` / `resume` / `stop` | Execution engine lifecycle controls |
| `POST /api/agent/replan` | Trigger delay detection, completed-work preservation, and schedule rebalancing |
| `GET /api/agent/activity` | Live execution traces, tool execution logs, and 30-tool registry |
| `GET/POST /api/goals`, `GET/POST/PATCH /api/tasks` | Goal & task CRUD + student mastery / retry controls |
| `GET /api/schedule`, `GET /api/history`, `GET /api/dashboard/metrics` | Schedules, memory/replanning audit, and dashboard telemetry |
| `POST /api/study/notes`, `/quiz`, `/evaluate` | Study notes, explanations, practice problems, quizzes, and grading |
