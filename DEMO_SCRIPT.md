# DeadlinePilot AI — Live Hackathon Demo Script (3–5 Minutes)

**Team NeuroNova | Theme 1: Autonomous Task Agents**

---

### Minute 0:00 – 0:45 | Problem & Vision (Screen 1: Landing Page)
1. Open `http://localhost:5173` showing **DeadlinePilot AI — "Your Personal AI Agent for Every Academic Goal."**
2. Explain the gap: students struggle with fragmented deadlines and weak subjects, while standard AI chatbots only give text advice without executing or managing schedules.
3. Click **Start Planning** to enter the **AI Command Center**.

### Minute 0:45 – 1:45 | Perception & Dependency-Aware Planning (Screen 3 & Screen 4)
1. Click the first demo command preset:  
   *"I have a Python examination in 5 days. I can study 3 hours daily. I need to complete loops, functions, lists, dictionaries and practice questions. I am weak in functions."*
2. Click **Send to Agent**. Show Gemini extracting the 5-day deadline, 3h/day budget, topics, and flagging **Functions** as a weak area.
3. Click **Review & Approve Plan in Smart Planner**.
4. Show the editable task breakdown (with dependencies and durations fitted to 15 hours) and the 5-day schedule.
5. Adjust a task priority or daily hours if desired, then click **Approve Plan** (demonstrating human-in-the-loop safety).

### Minute 1:45 – 2:45 | Real Gemini Function Calling & Verification (Screen 4, 6, 7)
1. Click **Run Autonomous Agent** in Smart Planner.
2. Open **Agent Activity Center** (`/activity`) to show real execution traces:
   - `GOAL_RECEIVED` → `GEMINI_ANALYSIS` → `PLAN_GENERATED` → `USER_APPROVED` → `TOOL_SELECTED` (Gemini Function Calling) → `TOOL_EXECUTED` → `RESULT_VERIFIED`.
3. Show the **Tool Executions** tab verifying persisted DB outputs and latency in milliseconds.
4. Open **AI Study Assistant** (`/study`) to inspect the generated study notes for the student's weak area (*Functions*) and optionally generate & grade a quick quiz.
5. Open **Task Management** (`/tasks`) and highlight that AI preparation (`AI Action: Verified`) is intentionally separated from `Student: Mastered` until the student confirms learning.

### Minute 2:45 – 4:00 | Autonomous Replanning Under Disruption (Screen 8 & Screen 2)
1. Navigate to **Replanning Center** (`/replan`).
2. Keep or enter the disruption: *"I could not study yesterday because I had college work."* (`Missed Days: 1`).
3. Click **Auto Replan**.
4. Show **OLD PLAN (v1) vs NEW REVISED PLAN (v2)**:
   - Completed tasks are preserved (`✓ [Preserved]`).
   - Remaining unfinished tasks are compressed and rebalanced into the remaining days.
   - Gemini explains exactly why and how the schedule adapted.
5. Finish on **Dashboard** (`/dashboard`) and **History & Memory** (`/history`) to show updated KPIs, weekly workload chart, and persistent `UserMemory`.
