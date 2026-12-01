from datetime import date, timedelta
from typing import Any, Dict, List
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.agent_routes import get_gemini_service
from app.auth import AuthenticatedUser, get_current_user
from app.database import Base, get_db
from app.models import User
from app.main import create_app
from app.services.gemini_client import GeminiAPIError, GeminiClientService


class FakeGeminiService(GeminiClientService):
    """Deterministic test double for Gemini API & Function Calling."""

    def __init__(self, fail_mode: bool = False):
        super().__init__(api_key="test-key", model="gemini-2.5-flash")
        self.fail_mode = fail_mode

    def is_configured(self) -> bool:
        return not self.fail_mode

    def generate_json(self, system_instruction: str, prompt: str, temperature: float = 0.2) -> Dict[str, Any]:
        if self.fail_mode:
            raise GeminiAPIError("Simulated Gemini outage", status_code=503)

        if "Goal Understanding Module" in system_instruction:
            return {
                "title": "Python Examination Preparation",
                "subject": "Python",
                "topics": ["Loops", "Functions", "Lists", "Dictionaries", "Practice Questions"],
                "weak_areas": ["Functions"],
                "constraints": ["3 hours daily study limit"],
                "deadline_days": 5,
                "available_hours_per_day": 3.0,
                "priorities": {"Functions": "CRITICAL", "Loops": "HIGH"},
                "clarification_needed": False,
                "clarification_questions": [],
                "concise_reasoning": "Prioritized Functions as a weak area before integrated practice.",
            }

        if "Planning Module" in system_instruction:
            return {
                "planning_rationale": "Structured 4-task dependency-aware plan fitting 15h budget.",
                "tasks": [
                    {
                        "temp_id": "t1",
                        "title": "Master Python Loops",
                        "description": "Review for/while loops and loop control.",
                        "topic": "Loops",
                        "priority": "HIGH",
                        "estimated_duration_minutes": 90,
                        "depends_on": [],
                        "execution_type": "AI_EXECUTABLE",
                        "assigned_tool": "generate_study_notes",
                    },
                    {
                        "temp_id": "t2",
                        "title": "Deep Dive: Python Functions",
                        "description": "Address weak area: parameters, scope, and return values.",
                        "topic": "Functions",
                        "priority": "CRITICAL",
                        "estimated_duration_minutes": 120,
                        "depends_on": ["t1"],
                        "execution_type": "AI_EXECUTABLE",
                        "assigned_tool": "explain_topic",
                    },
                    {
                        "temp_id": "t3",
                        "title": "Lists & Dictionaries Practice",
                        "description": "Work through core data structure exercises.",
                        "topic": "Lists and Dictionaries",
                        "priority": "MEDIUM",
                        "estimated_duration_minutes": 90,
                        "depends_on": ["t2"],
                        "execution_type": "AI_EXECUTABLE",
                        "assigned_tool": "generate_practice_questions",
                    },
                    {
                        "temp_id": "t4",
                        "title": "Timed Self-Review Session",
                        "description": "Student solves mock paper offline.",
                        "topic": "Practice Questions",
                        "priority": "HIGH",
                        "estimated_duration_minutes": 90,
                        "depends_on": ["t3"],
                        "execution_type": "STUDENT_TASK",
                        "assigned_tool": None,
                    },
                ],
            }

        if "multiple-choice quiz" in system_instruction:
            return {
                "questions": [
                    {
                        "id": "q1",
                        "question": "Which keyword defines a function in Python?",
                        "options": ["A) func", "B) def", "C) define", "D) fn"],
                        "correct_answer": "B) def",
                        "explanation": "Python uses `def` to define functions.",
                    },
                    {
                        "id": "q2",
                        "question": "What does a function without a return statement return?",
                        "options": ["A) 0", "B) False", "C) None", "D) Empty string"],
                        "correct_answer": "C) None",
                        "explanation": "Functions return None by default.",
                    },
                ]
            }

        return {
            "intent": "PLAN_GOAL",
            "reply": "I have analyzed your Python exam goal and drafted a structured plan.",
            "should_generate_plan": True,
            "clarification_questions": [],
        }

    def generate_text(self, system_instruction: str, prompt: str, temperature: float = 0.4) -> str:
        if self.fail_mode:
            raise GeminiAPIError("Simulated Gemini outage", status_code=503)
        return f"### Verified Study Output\n\nGenerated content for prompt: {prompt[:80]}"

    def select_tool_call(
        self,
        system_instruction: str,
        prompt: str,
        function_declarations: List[Dict[str, Any]],
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        if self.fail_mode:
            raise GeminiAPIError("Simulated Gemini function calling error", status_code=503)
        if "Functions" in prompt:
            return {"function_calls": [{"name": "explain_topic", "args": {"topic": "Functions", "focus_weak_area": True}}], "text": ""}
        if "Practice" in prompt or "Lists" in prompt:
            return {"function_calls": [{"name": "generate_practice_questions", "args": {"topic": "Lists and Dictionaries"}}], "text": ""}
        return {"function_calls": [{"name": "generate_study_notes", "args": {"topic": "Loops"}}], "text": ""}


def _make_test_env(tmp_path, fail_mode: bool = False):
    db_file = tmp_path / "test_dp.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    fake_gemini = FakeGeminiService(fail_mode=fail_mode)
    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_gemini_service] = lambda: fake_gemini

    db = TestingSessionLocal()
    test_user = User(id="00000000-0000-4000-8000-000000000001", name="Test Student", email="test@example.com")
    db.add(test_user)
    db.commit()
    db.close()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="00000000-0000-4000-8000-000000000001", name="Test Student", email="test@example.com"
    )

    return app, engine, TestingSessionLocal, db_url


def test_protected_api_rejects_missing_bearer_token(tmp_path):
    app, engine, _, _ = _make_test_env(tmp_path)
    del app.dependency_overrides[get_current_user]
    try:
        response = TestClient(app).get("/api/goals")
        assert response.status_code == 401
        assert "Sign in" in response.json()["detail"]
    finally:
        engine.dispose()


def test_cors_wildcard_supports_vercel_origin(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("CORS_ORIGINS", "*")
    get_settings.cache_clear()
    try:
        app = create_app()
        res = TestClient(app).options(
            "/api/goals",
            headers={
                "Origin": "https://deadlinepilot-ai.vercel.app",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == "https://deadlinepilot-ai.vercel.app"
        assert res.headers.get("access-control-allow-credentials") == "true"
    finally:
        get_settings.cache_clear()


def test_full_agentic_workflow_and_persistence(tmp_path):
    app, engine, SessionMaker, db_url = _make_test_env(tmp_path, fail_mode=False)
    client = TestClient(app)

    # Health check & unified SPA check
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    spa_root = client.get("/")
    assert spa_root.status_code == 200
    assert "DeadlinePilot AI" in spa_root.text

    spa_route = client.get("/dashboard")
    assert spa_route.status_code == 200
    assert "DeadlinePilot AI" in spa_route.text

    api_404 = client.get("/api/does-not-exist")
    assert api_404.status_code == 404

    # Test 1 & 2: Create student goal & generate plan
    plan_res = client.post(
        "/api/agent/plan",
        json={
            "instruction": "I have a Python examination in 5 days. I can study 3 hours daily. I need loops, functions, lists, dictionaries. I am weak in functions."
        },
    )
    assert plan_res.status_code == 200, plan_res.text
    plan_data = plan_res.json()
    goal_id = plan_data["goal"]["id"]
    assert plan_data["goal"]["status"] == "PENDING_APPROVAL"
    assert len(plan_data["tasks"]) == 4
    assert len(plan_data["schedule"]) == 5

    # Cannot execute before human approval
    blocked_exec = client.post("/api/agent/execute", json={"goal_id": goal_id, "max_steps": 2})
    assert blocked_exec.status_code == 409

    # Test 3: Approve plan (with edited daily hours)
    approve_res = client.post(
        "/api/agent/approve",
        json={"goal_id": goal_id, "available_hours_per_day": 3.5},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["goal"]["status"] == "APPROVED"
    assert approve_res.json()["goal"]["available_hours_per_day"] == 3.5

    # Test 4: Execute tasks via Gemini Function Calling & verify DB records
    exec_res = client.post("/api/agent/execute", json={"goal_id": goal_id, "max_steps": 2})
    assert exec_res.status_code == 200, exec_res.text
    exec_data = exec_res.json()
    assert exec_data["steps_executed"] == 2
    assert all(item["verified"] is True for item in exec_data["executed"])

    # Check AI completion vs student completion separation
    tasks = client.get(f"/api/tasks?goal_id={goal_id}").json()["tasks"]
    done_ai = [t for t in tasks if t["status"] == "DONE"]
    assert len(done_ai) == 2
    assert all(t["ai_action_completed"] is True and t["student_completed"] is False for t in done_ai)

    # Check real execution trace & tool executions
    activity = client.get(f"/api/agent/activity?goal_id={goal_id}").json()
    assert len(activity["tool_executions"]) >= 2
    assert any(a["event_type"] == "RESULT_VERIFIED" for a in activity["activities"])

    # Pause & Stop controls
    assert client.post("/api/agent/pause", json={"goal_id": goal_id}).status_code == 200

    # Test 5 & 6: Missed study session -> Autonomous Replanning preserving completed work
    replan_res = client.post(
        "/api/agent/replan",
        json={
            "goal_id": goal_id,
            "reason": "I could not study yesterday because I had college work.",
            "missed_days": 1,
        },
    )
    assert replan_res.status_code == 200, replan_res.text
    replan_data = replan_res.json()
    assert replan_data["from_version"] == 1
    assert replan_data["to_version"] == 2
    assert len(replan_data["preserved_task_ids"]) == 2
    assert len(replan_data["old_schedule"]) > 0
    assert len(replan_data["new_schedule"]) > 0

    # Test 7: Persistence across backend restart (new engine & app pointing to same SQLite DB)
    engine.dispose()
    engine2 = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    Session2 = sessionmaker(autocommit=False, autoflush=False, bind=engine2, future=True)
    app2 = create_app()
    app2.dependency_overrides[get_db] = lambda: (yield from _yield_session(Session2))
    app2.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="00000000-0000-4000-8000-000000000001", name="Test Student", email="test@example.com"
    )
    client2 = TestClient(app2)

    persisted_goals = client2.get("/api/goals").json()["goals"]
    assert len(persisted_goals) == 1
    assert persisted_goals[0]["id"] == goal_id
    assert persisted_goals[0]["plan_version"] == 2

    history = client2.get(f"/api/history?goal_id={goal_id}").json()
    assert len(history["replanning_history"]) == 1
    assert len(history["user_memory"]) >= 1

    metrics = client2.get("/api/dashboard/metrics").json()
    assert metrics["kpis"]["total_goals"] == 1
    assert metrics["kpis"]["completed_tasks"] == 2
    engine2.dispose()


def _yield_session(session_maker):
    db = session_maker()
    try:
        yield db
    finally:
        db.close()


def test_api_failure_handling_and_recovery(tmp_path):
    app, engine, SessionMaker, _ = _make_test_env(tmp_path, fail_mode=True)
    client = TestClient(app)

    # Test 8: Gemini outage returns structured error, never fakes success
    res = client.post("/api/agent/plan", json={"instruction": "Study physics in 3 days"})
    assert res.status_code == 503
    assert "Gemini" in res.json()["detail"]

    # Create goal & task directly, approve, then fail execution due to Gemini error -> task marked FAILED
    goal_res = client.post(
        "/api/goals",
        json={
            "title": "Physics Exam",
            "raw_instruction": "Study physics",
            "subject": "Physics",
            "deadline": (date.today() + timedelta(days=3)).isoformat(),
            "available_hours_per_day": 2.0,
        },
    )
    assert goal_res.status_code == 201
    goal_id = goal_res.json()["goal"]["id"]

    task_res = client.post(
        "/api/tasks",
        json={"goal_id": goal_id, "title": "Kinematics Notes", "topic": "Kinematics"},
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["task"]["id"]

    exec_fail = client.post("/api/agent/execute", json={"goal_id": goal_id, "max_steps": 1})
    assert exec_fail.status_code == 200
    assert exec_fail.json()["executed"][0]["status"] == "FAILED"

    # Recover by switching Gemini back online and retrying task
    app.dependency_overrides[get_gemini_service] = lambda: FakeGeminiService(fail_mode=False)
    retry_res = client.patch(f"/api/tasks/{task_id}", json={"retry": True})
    assert retry_res.status_code == 200
    assert retry_res.json()["task"]["status"] == "PENDING"

    exec_ok = client.post("/api/agent/execute", json={"goal_id": goal_id, "max_steps": 1})
    assert exec_ok.status_code == 200
    assert exec_ok.json()["executed"][0]["status"] == "DONE"
    engine.dispose()


def test_study_assistant_and_tool_registry(tmp_path):
    from app.tools.registry import tool_registry
    from app.api.study_routes import create_study_notes

    tools = tool_registry.list_tools()
    assert len(tools) == 30
    decls = tool_registry.get_gemini_declarations()
    assert len(decls) == 30
    assert all("name" in d and "parameters" in d for d in decls)

    app, engine, SessionMaker, _ = _make_test_env(tmp_path, fail_mode=False)
    # Override GeminiClientService used inside study_routes by monkeypatching
    import app.api.study_routes as study_routes
    orig_cls = study_routes.GeminiClientService
    study_routes.GeminiClientService = lambda: FakeGeminiService(fail_mode=False)
    try:
        client = TestClient(app)

        notes_res = client.post("/api/study/notes", json={"topic": "Python Functions", "mode": "notes", "focus_weak_area": True})
        assert notes_res.status_code == 200
        assert notes_res.json()["material_type"] == "NOTES"

        quiz_res = client.post("/api/study/quiz", json={"topic": "Python Functions", "num_questions": 2})
        assert quiz_res.status_code == 200
        quiz_id = quiz_res.json()["quiz_id"]

        eval_res = client.post(
            "/api/study/evaluate",
            json={"quiz_id": quiz_id, "answers": {"q1": "B) def", "q2": "C) None"}},
        )
        assert eval_res.status_code == 200
        assert eval_res.json()["score"] == 2
        assert eval_res.json()["percentage"] == 100.0
    finally:
        study_routes.GeminiClientService = orig_cls
        engine.dispose()


def test_dashboard_metrics_scoped_per_user_and_read_only(tmp_path):
    from app.models import ToolExecution, User

    app, engine, SessionMaker, _ = _make_test_env(tmp_path, fail_mode=False)
    try:
        client = TestClient(app)
        res_create = client.post(
            "/api/goals",
            json={
                "title": "Owner Goal",
                "raw_instruction": "Study biology",
                "subject": "Biology",
                "deadline": (date.today() + timedelta(days=4)).isoformat(),
                "available_hours_per_day": 2.0,
            },
        )
        assert res_create.status_code == 201

        db = SessionMaker()
        before_execs = db.query(ToolExecution).count()
        other_user = User(id="usr_other", email="other@example.com", name="Other Student")
        db.add(other_user)
        db.commit()
        db.close()

        # Owner sees 1 goal without polluting tool_executions
        owner_metrics = client.get("/api/dashboard/metrics")
        assert owner_metrics.status_code == 200
        assert owner_metrics.json()["kpis"]["total_goals"] == 1

        db = SessionMaker()
        after_execs = db.query(ToolExecution).count()
        assert after_execs == before_execs
        db.close()

        # Second user sees 0 goals (isolated)
        app.dependency_overrides[get_current_user] = lambda: User(id="usr_other", email="other@example.com", name="Other Student")
        other_metrics = client.get("/api/dashboard/metrics")
        assert other_metrics.status_code == 200
        assert other_metrics.json()["kpis"]["total_goals"] == 0
    finally:
        engine.dispose()


