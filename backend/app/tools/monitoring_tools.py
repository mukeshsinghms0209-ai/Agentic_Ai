from datetime import date
from typing import Any, Dict, Optional
from pydantic import BaseModel

from app.models import Goal, Task
from app.tools.context import ToolContext
from app.utils.serializers import serialize_task


class OptionalGoalArgs(BaseModel):
    goal_id: Optional[str] = None


def calculate_completion_percentage(ctx: ToolContext, args: OptionalGoalArgs) -> Dict[str, Any]:
    query = ctx.db.query(Task)
    if args.goal_id:
        query = query.filter(Task.goal_id == args.goal_id)
    tasks = query.all()
    total = len(tasks)
    if total == 0:
        return {
            "goal_id": args.goal_id,
            "total_tasks": 0,
            "ai_completed_tasks": 0,
            "student_completed_tasks": 0,
            "ai_completion_percentage": 0.0,
            "student_completion_percentage": 0.0,
        }
    ai_done = sum(1 for t in tasks if t.status == "DONE")
    student_done = sum(1 for t in tasks if t.student_completed)
    return {
        "goal_id": args.goal_id,
        "total_tasks": total,
        "ai_completed_tasks": ai_done,
        "student_completed_tasks": student_done,
        "ai_completion_percentage": round((ai_done / total) * 100.0, 1),
        "student_completion_percentage": round((student_done / total) * 100.0, 1),
    }


def get_pending_tasks(ctx: ToolContext, args: OptionalGoalArgs) -> Dict[str, Any]:
    query = ctx.db.query(Task).filter(Task.status.in_(["PENDING", "BLOCKED"]))
    if args.goal_id:
        query = query.filter(Task.goal_id == args.goal_id)
    tasks = query.order_by(Task.priority_score.desc(), Task.order_index.asc()).all()
    return {"count": len(tasks), "tasks": [serialize_task(t) for t in tasks]}


def get_overdue_tasks(ctx: ToolContext, args: OptionalGoalArgs) -> Dict[str, Any]:
    today = date.today()
    query = ctx.db.query(Task).filter(
        Task.due_date < today,
        Task.status != "DONE",
    )
    if args.goal_id:
        query = query.filter(Task.goal_id == args.goal_id)
    tasks = query.order_by(Task.due_date.asc()).all()
    return {"count": len(tasks), "as_of": today.isoformat(), "tasks": [serialize_task(t) for t in tasks]}


def analyze_progress(ctx: ToolContext, args: OptionalGoalArgs) -> Dict[str, Any]:
    query = ctx.db.query(Task)
    if args.goal_id:
        query = query.filter(Task.goal_id == args.goal_id)
    tasks = query.all()
    today = date.today()

    by_status: Dict[str, int] = {"PENDING": 0, "RUNNING": 0, "DONE": 0, "FAILED": 0, "BLOCKED": 0}
    overdue = 0
    for t in tasks:
        by_status[t.status] = by_status.get(t.status, 0) + 1
        if t.due_date < today and t.status != "DONE":
            overdue += 1

    completion = calculate_completion_percentage(ctx, args)
    risk_level = "LOW"
    if by_status["FAILED"] > 0 or overdue > 0:
        risk_level = "HIGH"
    elif by_status["BLOCKED"] > 0:
        risk_level = "MEDIUM"

    return {
        **completion,
        "status_breakdown": by_status,
        "overdue_tasks": overdue,
        "risk_level": risk_level,
    }


def generate_progress_report(ctx: ToolContext, args: OptionalGoalArgs) -> Dict[str, Any]:
    analysis = analyze_progress(ctx, args)
    goal_info = None
    if args.goal_id:
        goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
        if goal:
            goal_info = {
                "id": goal.id,
                "title": goal.title,
                "deadline": goal.deadline.isoformat(),
                "status": goal.status,
                "plan_version": goal.plan_version,
            }

    pending = get_pending_tasks(ctx, args)["tasks"]
    next_actions = [t["title"] for t in pending[:3]]
    summary = (
        f"AI execution completed {analysis['ai_completed_tasks']}/{analysis['total_tasks']} tasks "
        f"({analysis['ai_completion_percentage']}%). Student confirmed mastery on "
        f"{analysis['student_completed_tasks']}/{analysis['total_tasks']} tasks "
        f"({analysis['student_completion_percentage']}%). Risk level: {analysis['risk_level']}."
    )
    return {
        "goal": goal_info,
        "analysis": analysis,
        "recommended_next_actions": next_actions,
        "summary": summary,
    }
