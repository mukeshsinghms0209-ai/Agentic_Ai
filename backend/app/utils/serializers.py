import json
from datetime import date, datetime
from typing import Any, Dict, List

from app.models import Goal, Schedule, Task


PRIORITY_SCORE_MAP = {
    "CRITICAL": 100,
    "HIGH": 80,
    "MEDIUM": 55,
    "LOW": 30,
}


def safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def safe_json_dumps(data: Any) -> str:
    def _default(obj: Any):
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        return str(obj)

    return json.dumps(data, default=_default, ensure_ascii=False)


def serialize_goal(goal: Goal) -> Dict[str, Any]:
    return {
        "id": goal.id,
        "user_id": goal.user_id,
        "title": goal.title,
        "raw_instruction": goal.raw_instruction,
        "subject": goal.subject,
        "topics": safe_json_loads(goal.topics_json, []),
        "weak_areas": safe_json_loads(goal.weak_areas_json, []),
        "constraints": safe_json_loads(goal.constraints_json, []),
        "priorities": safe_json_loads(goal.priorities_json, {}),
        "deadline": goal.deadline.isoformat() if goal.deadline else None,
        "available_hours_per_day": goal.available_hours_per_day,
        "total_estimated_hours": goal.total_estimated_hours,
        "status": goal.status,
        "plan_version": goal.plan_version,
        "clarification_needed": goal.clarification_needed,
        "clarification_questions": safe_json_loads(goal.clarification_questions_json, []),
        "agent_reasoning": goal.agent_reasoning,
        "created_at": goal.created_at.isoformat() if goal.created_at else None,
        "updated_at": goal.updated_at.isoformat() if goal.updated_at else None,
    }


def serialize_task(task: Task, depends_on: List[str] | None = None) -> Dict[str, Any]:
    deps = depends_on
    if deps is None:
        deps = [d.depends_on_task_id for d in (task.dependencies or [])]
    return {
        "id": task.id,
        "goal_id": task.goal_id,
        "title": task.title,
        "description": task.description,
        "topic": task.topic,
        "priority": task.priority,
        "priority_score": task.priority_score,
        "estimated_duration_minutes": task.estimated_duration_minutes,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "scheduled_date": task.scheduled_date.isoformat() if task.scheduled_date else None,
        "status": task.status,
        "execution_type": task.execution_type,
        "assigned_tool": task.assigned_tool,
        "ai_action_completed": task.ai_action_completed,
        "student_completed": task.student_completed,
        "retry_count": task.retry_count,
        "max_retries": task.max_retries,
        "last_error": task.last_error,
        "plan_version": task.plan_version,
        "order_index": task.order_index,
        "is_preserved": task.is_preserved,
        "depends_on": deps,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def serialize_schedule_day(sched: Schedule) -> Dict[str, Any]:
    return {
        "id": sched.id,
        "goal_id": sched.goal_id,
        "plan_version": sched.plan_version,
        "schedule_date": sched.schedule_date.isoformat() if sched.schedule_date else None,
        "day_number": sched.day_number,
        "allocated_hours": sched.allocated_hours,
        "available_hours": sched.available_hours,
        "items": safe_json_loads(sched.items_json, []),
        "is_active": sched.is_active,
        "notes": sched.notes,
    }
