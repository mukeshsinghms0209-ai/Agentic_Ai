from datetime import date
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import Goal, Task, TaskDependency
from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiClientService
from app.tools.context import ToolContext
from app.tools.registry import tool_registry
from app.tools.scheduling_tools import GenerateDailyScheduleArgs
from app.utils.serializers import PRIORITY_SCORE_MAP, safe_json_dumps, serialize_goal, serialize_task


class PlannerAgent:
    """Stages 2 & 3 (Reasoning & Planning): Builds dependency-aware plans fitting the student's time budget."""

    def create_plan(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        user_id: str,
        raw_instruction: str,
        understood: Dict[str, Any],
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        total_budget_hours = round(understood["deadline_days"] * understood["available_hours_per_day"], 2)
        total_budget_minutes = int(total_budget_hours * 60)

        system_instruction = (
            "You are DeadlinePilot AI's Planning Module. Generate a realistic, dependency-aware task plan as STRICT JSON.\n"
            "Available AI execution tools for AI_EXECUTABLE or HYBRID tasks:\n"
            "- generate_study_notes (study notes for a topic)\n"
            "- explain_topic (deep intuitive explanation for a weak area)\n"
            "- generate_practice_questions (worked exam practice problems)\n"
            "- generate_quiz (interactive quiz to verify mastery)\n"
            "Return JSON with keys:\n"
            "- planning_rationale (string, 2-3 sentences)\n"
            "- tasks (array of 4 to 8 task objects), each with:\n"
            "  - temp_id (string like 't1', 't2')\n"
            "  - title (string)\n"
            "  - description (string)\n"
            "  - topic (string)\n"
            "  - priority ('CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW')\n"
            "  - estimated_duration_minutes (integer 30..180)\n"
            "  - depends_on (array of earlier temp_ids)\n"
            "  - execution_type ('AI_EXECUTABLE' | 'HYBRID' | 'STUDENT_TASK')\n"
            "  - assigned_tool ('generate_study_notes' | 'explain_topic' | 'generate_practice_questions' | 'generate_quiz' | null)\n"
            f"IMPORTANT: Sum of estimated_duration_minutes across all tasks MUST NOT exceed {total_budget_minutes} minutes "
            f"({total_budget_hours} hours total across {understood['deadline_days']} days). Prioritize weak areas first."
        )

        prompt = (
            f"Goal Title: {understood['title']}\n"
            f"Subject: {understood['subject']}\n"
            f"Topics: {understood['topics']}\n"
            f"Weak Areas: {understood['weak_areas']}\n"
            f"Constraints: {understood['constraints']}\n"
            f"Available Days: {understood['deadline_days']}\n"
            f"Hours/Day: {understood['available_hours_per_day']}\n"
            f"Total Budget: {total_budget_hours} hours ({total_budget_minutes} minutes)\n"
        )

        plan_json = gemini.generate_json(system_instruction=system_instruction, prompt=prompt, temperature=0.2)
        raw_tasks: List[Dict[str, Any]] = plan_json.get("tasks") or []
        rationale = str(plan_json.get("planning_rationale") or understood["concise_reasoning"])

        # Enforce total time budget deterministically so plan always fits available hours
        total_mins = sum(max(15, int(t.get("estimated_duration_minutes", 60))) for t in raw_tasks)
        if total_mins > total_budget_minutes and total_mins > 0:
            scale = total_budget_minutes / total_mins
            for t in raw_tasks:
                scaled = max(25, int(round(int(t.get("estimated_duration_minutes", 60)) * scale / 5.0) * 5))
                t["estimated_duration_minutes"] = scaled

        goal = Goal(
            user_id=user_id,
            title=understood["title"],
            raw_instruction=raw_instruction,
            subject=understood["subject"],
            topics_json=safe_json_dumps(understood["topics"]),
            weak_areas_json=safe_json_dumps(understood["weak_areas"]),
            constraints_json=safe_json_dumps(understood["constraints"]),
            priorities_json=safe_json_dumps(understood["priorities"]),
            deadline=date.fromisoformat(understood["deadline"]),
            available_hours_per_day=understood["available_hours_per_day"],
            status="PENDING_APPROVAL",
            plan_version=1,
            clarification_needed=understood["clarification_needed"],
            clarification_questions_json=safe_json_dumps(understood["clarification_questions"]),
            agent_reasoning=rationale,
        )
        db.add(goal)
        db.flush()

        temp_to_real_id: Dict[str, str] = {}
        created_tasks: List[Task] = []
        for idx, item in enumerate(raw_tasks):
            priority = str(item.get("priority", "MEDIUM")).upper()
            if priority not in PRIORITY_SCORE_MAP:
                priority = "MEDIUM"
            exec_type = str(item.get("execution_type", "AI_EXECUTABLE")).upper()
            if exec_type not in ("AI_EXECUTABLE", "STUDENT_TASK", "HYBRID"):
                exec_type = "AI_EXECUTABLE"
            assigned_tool = item.get("assigned_tool")
            if exec_type != "STUDENT_TASK" and assigned_tool not in (
                "generate_study_notes",
                "explain_topic",
                "generate_practice_questions",
                "generate_quiz",
            ):
                assigned_tool = "generate_study_notes"

            task = Task(
                goal_id=goal.id,
                title=str(item.get("title") or f"Study {item.get('topic', goal.subject)}").strip(),
                description=str(item.get("description") or "").strip(),
                topic=str(item.get("topic") or goal.subject).strip(),
                priority=priority,
                priority_score=PRIORITY_SCORE_MAP[priority],
                estimated_duration_minutes=max(15, min(int(item.get("estimated_duration_minutes") or 60), 360)),
                due_date=goal.deadline,
                status="PENDING",
                execution_type=exec_type,
                assigned_tool=assigned_tool if exec_type != "STUDENT_TASK" else None,
                plan_version=1,
                order_index=idx,
            )
            db.add(task)
            db.flush()
            temp_id = str(item.get("temp_id") or f"t{idx + 1}")
            temp_to_real_id[temp_id] = task.id
            created_tasks.append(task)

        # Persist dependencies
        for idx, item in enumerate(raw_tasks):
            real_task = created_tasks[idx]
            for dep_temp in item.get("depends_on") or []:
                dep_real = temp_to_real_id.get(str(dep_temp))
                if dep_real and dep_real != real_task.id:
                    db.add(TaskDependency(task_id=real_task.id, depends_on_task_id=dep_real))

        db.commit()

        # Use Scheduling Tool to build initial draft daily schedule
        ctx = ToolContext(db=db, gemini=gemini, user_id=user_id, run_id=run_id, goal_id=goal.id)
        sched_res = tool_registry.execute_tool(
            ctx,
            "generate_daily_schedule",
            {"goal_id": goal.id, "preserve_completed": True},
            stage="PLAN",
        )

        db.refresh(goal)
        refreshed_tasks = db.query(Task).filter(Task.goal_id == goal.id).order_by(Task.order_index.asc()).all()

        log_activity(
            db,
            run_id=run_id,
            goal_id=goal.id,
            stage="PLAN",
            event_type="PLAN_GENERATED",
            title=f"Generated {len(refreshed_tasks)}-task study plan (awaiting approval)",
            detail=rationale,
            output_data={"task_count": len(refreshed_tasks), "total_hours": goal.total_estimated_hours},
            success=True,
        )
        db.commit()

        return {
            "goal": serialize_goal(goal),
            "tasks": [serialize_task(t) for t in refreshed_tasks],
            "schedule": sched_res.get("output", {}).get("schedule", []),
            "awaiting_approval": True,
        }
