from datetime import date
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import AgentRun, Goal, Task, TaskDependency
from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiClientService
from app.tools.context import ToolContext, ensure_default_user
from app.tools.registry import tool_registry
from app.utils.serializers import PRIORITY_SCORE_MAP, safe_json_loads, serialize_goal, serialize_task
from app.agents.goal_agent import GoalUnderstandingAgent
from app.agents.planner_agent import PlannerAgent
from app.agents.execution_agent import ExecutionEngineAgent
from app.agents.monitoring_agent import MonitoringAgent
from app.agents.replanning_agent import ReplanningAgent
from app.agents.memory_manager import MemoryManager


class AgentOrchestrator:
    """Central Agent Orchestrator coordinating Perception, Reasoning, Planning, Approval, Execution, Monitoring & Replanning."""

    def __init__(self) -> None:
        self.memory = MemoryManager()
        self.goal_agent = GoalUnderstandingAgent()
        self.planner_agent = PlannerAgent()
        self.execution_agent = ExecutionEngineAgent()
        self.monitoring_agent = MonitoringAgent()
        self.replanning_agent = ReplanningAgent()

    def chat(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        message: str,
        goal_id: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        user = ensure_default_user(db)
        memories = self.memory.recall_memories(db, user.id)
        lower_msg = message.lower()

        # Detect if user is reporting a missed session / delay on an active goal -> trigger replanning intent
        replan_keywords = ("missed", "could not study", "couldn't study", "delayed", "skipped", "behind schedule", "fell behind")
        if goal_id and any(kw in lower_msg for kw in replan_keywords):
            replan_res = self.replan(
                db,
                gemini,
                goal_id=goal_id,
                reason=message,
                missed_days=1,
            )
            return {
                "intent": "REPLAN",
                "reply": replan_res.get("explanation", "Schedule rebalanced."),
                "replan": replan_res,
                "goal": replan_res.get("goal"),
            }

        goal_context = ""
        if goal_id:
            goal = db.query(Goal).filter(Goal.id == goal_id).first()
            if goal:
                tasks = db.query(Task).filter(Task.goal_id == goal.id).all()
                goal_context = (
                    f"Active Goal: {goal.title} (Status: {goal.status}, Deadline: {goal.deadline.isoformat()}, "
                    f"Tasks: {len(tasks)}, Done: {sum(1 for t in tasks if t.status == 'DONE')})."
                )

        # Use Gemini to decide whether this is a new goal planning request or an interactive guidance/clarification turn
        hist_text = "\n".join(
            f"{m.get('role', 'user')}: {m.get('content', '')}" for m in (conversation_history or [])[-6:]
        )
        system_instruction = (
            "You are DeadlinePilot AI, an autonomous student productivity agent. "
            "Respond with STRICT JSON containing:\n"
            "- intent ('PLAN_GOAL' | 'CHECK_PROGRESS' | 'ASK_CLARIFICATION' | 'GENERAL_GUIDANCE')\n"
            "- reply (string, concise, helpful response)\n"
            "- should_generate_plan (boolean; true if the message describes an academic goal, exam, project, or assignment to plan)\n"
            "- clarification_questions (array of strings, if key info like subject or deadline is missing)"
        )
        prompt = (
            f"Memory:\n{memories[:5]}\n"
            f"{goal_context}\n"
            f"Recent conversation:\n{hist_text}\n\n"
            f"Current student message: {message}"
        )

        decision = gemini.generate_json(system_instruction=system_instruction, prompt=prompt, temperature=0.2)
        intent = str(decision.get("intent") or "GENERAL_GUIDANCE")
        should_plan = bool(decision.get("should_generate_plan", False)) or intent == "PLAN_GOAL"

        if should_plan:
            plan_result = self.plan_goal(db, gemini, instruction=message)
            return {
                "intent": "PLAN_GOAL",
                "reply": decision.get("reply") or f"I analyzed your goal and prepared a {len(plan_result['tasks'])}-task study plan awaiting your approval.",
                "plan": plan_result,
                "goal": plan_result["goal"],
                "clarification_needed": plan_result["goal"]["clarification_needed"],
                "clarification_questions": plan_result["goal"]["clarification_questions"],
            }

        log_activity(
            db,
            goal_id=goal_id,
            stage="REASON",
            event_type="AGENT_CHAT_RESPONSE",
            title=f"Responded to student ({intent})",
            detail=decision.get("reply", ""),
            input_data={"message": message},
            output_data=decision,
            success=True,
        )
        db.commit()

        return {
            "intent": intent,
            "reply": decision.get("reply", ""),
            "clarification_questions": decision.get("clarification_questions", []),
        }

    def plan_goal(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        instruction: str,
        available_hours_per_day: Optional[float] = None,
        deadline_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        user = ensure_default_user(db)
        memories = self.memory.recall_memories(db, user.id)

        run = AgentRun(
            run_type="PLAN",
            current_stage="PERCEIVE",
            status="RUNNING",
            max_steps=4,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        try:
            understood = self.goal_agent.analyze_instruction(
                db,
                gemini,
                instruction=instruction,
                memories=memories,
                override_hours=available_hours_per_day,
                override_deadline_days=deadline_days,
                run_id=run.id,
            )
            run.current_stage = "PLAN"
            plan_result = self.planner_agent.create_plan(
                db,
                gemini,
                user_id=user.id,
                raw_instruction=instruction,
                understood=understood,
                run_id=run.id,
            )
            goal_obj = db.query(Goal).filter(Goal.id == plan_result["goal"]["id"]).first()
            if goal_obj:
                run.goal_id = goal_obj.id
                self.memory.record_goal_memories(
                    db,
                    goal_obj,
                    understood["weak_areas"],
                    understood["constraints"],
                )
            run.status = "COMPLETED"
            run.steps_executed = 2
            run.summary = f"Created plan v1 with {len(plan_result['tasks'])} tasks awaiting human approval."
            db.commit()
            return plan_result
        except Exception as exc:
            run.status = "FAILED"
            run.error_message = str(exc)
            db.commit()
            raise

    def approve_plan(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        available_hours_per_day: Optional[float] = None,
        edited_tasks: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        goal = db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            return {"error": f"Goal '{goal_id}' not found.", "status_code": 404}

        if available_hours_per_day is not None:
            goal.available_hours_per_day = available_hours_per_day

        if edited_tasks is not None:
            # Reconcile edited task list from Smart Planner UI (edit, add, remove, reorder)
            existing_by_id = {
                t.id: t for t in db.query(Task).filter(Task.goal_id == goal.id).all()
            }
            kept_ids = set()
            for idx, item in enumerate(edited_tasks):
                tid = item.get("id")
                priority = str(item.get("priority", "MEDIUM")).upper()
                if priority not in PRIORITY_SCORE_MAP:
                    priority = "MEDIUM"
                exec_type = str(item.get("execution_type", "AI_EXECUTABLE")).upper()
                due_val = item.get("due_date") or goal.deadline
                if isinstance(due_val, str):
                    due_val = date.fromisoformat(due_val)

                if tid and tid in existing_by_id:
                    t = existing_by_id[tid]
                    t.title = item["title"]
                    t.description = item.get("description", "")
                    t.topic = item.get("topic", goal.subject)
                    t.priority = priority
                    t.priority_score = PRIORITY_SCORE_MAP[priority]
                    t.estimated_duration_minutes = item.get("estimated_duration_minutes", 60)
                    t.due_date = due_val
                    t.execution_type = exec_type
                    t.assigned_tool = item.get("assigned_tool") or ("generate_study_notes" if exec_type != "STUDENT_TASK" else None)
                    t.order_index = idx
                    kept_ids.add(tid)
                else:
                    new_task = Task(
                        goal_id=goal.id,
                        title=item["title"],
                        description=item.get("description", ""),
                        topic=item.get("topic", goal.subject),
                        priority=priority,
                        priority_score=PRIORITY_SCORE_MAP[priority],
                        estimated_duration_minutes=item.get("estimated_duration_minutes", 60),
                        due_date=due_val,
                        status="PENDING",
                        execution_type=exec_type,
                        assigned_tool=item.get("assigned_tool") or ("generate_study_notes" if exec_type != "STUDENT_TASK" else None),
                        plan_version=goal.plan_version,
                        order_index=idx,
                    )
                    db.add(new_task)
                    db.flush()
                    kept_ids.add(new_task.id)

            # Remove tasks deleted by student before approval (only uncompleted ones)
            for old_id, old_task in existing_by_id.items():
                if old_id not in kept_ids and old_task.status != "DONE":
                    db.query(TaskDependency).filter(
                        (TaskDependency.task_id == old_id) | (TaskDependency.depends_on_task_id == old_id)
                    ).delete()
                    db.delete(old_task)

        goal.status = "APPROVED"
        db.commit()

        # Re-generate schedule using scheduling tool after human edits
        ctx = ToolContext(db=db, gemini=gemini, user_id=goal.user_id, goal_id=goal.id)
        sched_res = tool_registry.execute_tool(
            ctx,
            "generate_daily_schedule",
            {"goal_id": goal.id, "preserve_completed": True},
            stage="APPROVE",
        )

        log_activity(
            db,
            goal_id=goal.id,
            stage="APPROVE",
            event_type="USER_APPROVED",
            title="Student approved study plan",
            detail=f"Approved plan v{goal.plan_version} with {goal.available_hours_per_day}h/day budget.",
            output_data={"goal_id": goal.id, "plan_version": goal.plan_version},
            success=True,
        )
        db.commit()
        db.refresh(goal)
        tasks = db.query(Task).filter(Task.goal_id == goal.id).order_by(Task.order_index.asc()).all()

        return {
            "approved": True,
            "goal": serialize_goal(goal),
            "tasks": [serialize_task(t) for t in tasks],
            "schedule": sched_res.get("output", {}).get("schedule", []),
        }

    def execute(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        max_steps: int = 6,
        task_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.execution_agent.execute_goal(
            db,
            gemini,
            goal_id=goal_id,
            max_steps=max_steps,
            target_task_id=task_id,
        )

    def control_execution(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        action: str,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        goal = db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            return {"error": f"Goal '{goal_id}' not found.", "status_code": 404}

        query = db.query(AgentRun).filter(AgentRun.goal_id == goal.id)
        if run_id:
            query = query.filter(AgentRun.id == run_id)
        run = query.order_by(AgentRun.started_at.desc()).first()

        if action == "PAUSE":
            if run:
                run.status = "PAUSED"
            goal.status = "PAUSED"
            log_activity(db, run_id=run.id if run else None, goal_id=goal.id, stage="ACT", event_type="EXECUTION_PAUSED", title="Execution paused by user", success=True)
            db.commit()
            return {"goal": serialize_goal(goal), "run_status": "PAUSED"}

        if action == "STOP":
            if run:
                run.status = "STOPPED"
            goal.status = "STOPPED"
            log_activity(db, run_id=run.id if run else None, goal_id=goal.id, stage="ACT", event_type="EXECUTION_STOPPED", title="Execution stopped by user", success=True)
            db.commit()
            return {"goal": serialize_goal(goal), "run_status": "STOPPED"}

        if action == "RESUME":
            goal.status = "APPROVED"
            db.commit()
            return self.execute(db, gemini, goal_id=goal.id, max_steps=6)

        return {"error": f"Unsupported control action '{action}'.", "status_code": 400}

    def replan(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        reason: str,
        missed_days: int = 1,
        missed_hours: float = 0.0,
        new_available_hours_per_day: Optional[float] = None,
    ) -> Dict[str, Any]:
        return self.replanning_agent.replan_goal(
            db,
            gemini,
            goal_id=goal_id,
            reason=reason,
            missed_days=missed_days,
            missed_hours=missed_hours,
            new_available_hours_per_day=new_available_hours_per_day,
        )


orchestrator = AgentOrchestrator()
