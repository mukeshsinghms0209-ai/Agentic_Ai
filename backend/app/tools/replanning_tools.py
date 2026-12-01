from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models import Goal, ReplanningHistory, Schedule, Task
from app.tools.context import ToolContext
from app.tools.scheduling_tools import GenerateDailyScheduleArgs, generate_daily_schedule
from app.utils.serializers import safe_json_dumps, safe_json_loads, serialize_schedule_day, serialize_task


class DetectDelaysArgs(BaseModel):
    goal_id: str
    missed_days: int = Field(default=0, ge=0, le=30)
    missed_hours: float = Field(default=0.0, ge=0.0, le=48.0)


class GoalOnlyArgs(BaseModel):
    goal_id: str


class GenerateRevisedScheduleArgs(BaseModel):
    goal_id: str
    reason: str
    missed_days: int = Field(default=1, ge=0, le=30)
    missed_hours: float = Field(default=0.0, ge=0.0, le=48.0)
    new_available_hours_per_day: Optional[float] = Field(default=None, gt=0, le=16)


class SaveReplanningHistoryArgs(BaseModel):
    goal_id: str
    from_version: int
    to_version: int
    reason: str
    trigger_message: str
    detected_problem: str
    preserved_task_ids: List[str]
    rescheduled_task_ids: List[str]
    old_schedule: List[Dict[str, Any]]
    new_schedule: List[Dict[str, Any]]
    explanation: str


def detect_delays(ctx: ToolContext, args: DetectDelaysArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}

    today = date.today()
    tasks = ctx.db.query(Task).filter(Task.goal_id == goal.id).all()
    overdue_tasks = [t for t in tasks if t.due_date < today and t.status != "DONE"]
    missed_scheduled = [
        t for t in tasks
        if t.scheduled_date is not None and t.scheduled_date < today and not t.student_completed and t.status != "DONE"
    ]
    unfinished = [t for t in tasks if t.status != "DONE" or not t.student_completed]
    days_left = max((goal.deadline - today).days + 1, 1)
    effective_days_left = max(days_left - args.missed_days, 1) if args.missed_days > 0 else days_left
    remaining_hours_needed = round(sum(t.estimated_duration_minutes for t in unfinished if t.status != "DONE") / 60.0, 2)
    available_capacity_hours = round(effective_days_left * goal.available_hours_per_day - args.missed_hours, 2)

    delay_detected = (
        args.missed_days > 0
        or args.missed_hours > 0
        or len(overdue_tasks) > 0
        or len(missed_scheduled) > 0
        or remaining_hours_needed > available_capacity_hours
    )

    return {
        "goal_id": goal.id,
        "delay_detected": delay_detected,
        "missed_days": args.missed_days,
        "missed_hours": args.missed_hours,
        "overdue_count": len(overdue_tasks),
        "missed_scheduled_count": len(missed_scheduled),
        "remaining_hours_needed": remaining_hours_needed,
        "available_capacity_hours": max(available_capacity_hours, 0.0),
        "days_until_deadline": days_left,
    }


def analyze_failed_tasks(ctx: ToolContext, args: GoalOnlyArgs) -> Dict[str, Any]:
    failed = (
        ctx.db.query(Task)
        .filter(Task.goal_id == args.goal_id, Task.status == "FAILED")
        .all()
    )
    return {
        "goal_id": args.goal_id,
        "failed_count": len(failed),
        "failed_tasks": [serialize_task(t) for t in failed],
    }


def preserve_completed_tasks(ctx: ToolContext, args: GoalOnlyArgs) -> Dict[str, Any]:
    completed = (
        ctx.db.query(Task)
        .filter(
            Task.goal_id == args.goal_id,
            (Task.status == "DONE") | (Task.student_completed == True),  # noqa: E712
        )
        .all()
    )
    preserved_ids: List[str] = []
    for t in completed:
        t.is_preserved = True
        preserved_ids.append(t.id)
    ctx.db.commit()
    return {
        "goal_id": args.goal_id,
        "preserved_count": len(preserved_ids),
        "preserved_task_ids": preserved_ids,
    }


def generate_revised_schedule(ctx: ToolContext, args: GenerateRevisedScheduleArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}

    # Capture old active schedule snapshot BEFORE modifying anything
    old_sched_rows = (
        ctx.db.query(Schedule)
        .filter(Schedule.goal_id == goal.id, Schedule.is_active == True)  # noqa: E712
        .order_by(Schedule.day_number.asc())
        .all()
    )
    old_schedule = [serialize_schedule_day(s) for s in old_sched_rows]
    from_version = goal.plan_version

    # Step 1: Preserve completed work
    preserved_info = preserve_completed_tasks(ctx, GoalOnlyArgs(goal_id=goal.id))
    preserved_ids = set(preserved_info["preserved_task_ids"])

    # Step 2: Re-evaluate failed tasks -> reset retryable failed tasks to PENDING for revised run
    all_tasks = ctx.db.query(Task).filter(Task.goal_id == goal.id).all()
    rescheduled_ids: List[str] = []
    weak_areas = {w.lower() for w in safe_json_loads(goal.weak_areas_json, [])}

    for task in all_tasks:
        if task.id in preserved_ids:
            continue
        if task.status == "FAILED":
            task.status = "PENDING"
            task.last_error = None
        # Boost weak-area and critical tasks during compressed timeline
        if task.topic.lower() in weak_areas and task.priority in ("MEDIUM", "LOW"):
            task.priority = "HIGH"
            task.priority_score = 85
        rescheduled_ids.append(task.id)

    # Step 3: Recalculate daily capacity
    today = date.today()
    start_date = today + timedelta(days=1) if (args.missed_days > 0 and today + timedelta(days=1) <= goal.deadline) else today
    remaining_days = max((goal.deadline - start_date).days + 1, 1)
    unfinished_minutes = sum(
        t.estimated_duration_minutes for t in all_tasks if t.id not in preserved_ids
    )
    required_daily = round((unfinished_minutes / 60.0) / remaining_days, 2)

    if args.new_available_hours_per_day is not None:
        goal.available_hours_per_day = args.new_available_hours_per_day
    elif required_daily > goal.available_hours_per_day:
        # Auto-recommend or slightly adjust capacity up to 1.5h buffer if needed so schedule remains feasible
        goal.available_hours_per_day = min(round(max(goal.available_hours_per_day, required_daily), 2), 10.0)

    goal.plan_version = from_version + 1
    for t in all_tasks:
        if t.id not in preserved_ids:
            t.plan_version = goal.plan_version

    ctx.db.commit()

    # Step 4: Generate new dependency-aware schedule preserving completed tasks
    new_sched_result = generate_daily_schedule(
        ctx,
        GenerateDailyScheduleArgs(
            goal_id=goal.id,
            start_date=start_date.isoformat(),
            preserve_completed=True,
        ),
    )
    new_schedule = new_sched_result.get("schedule", [])

    return {
        "goal_id": goal.id,
        "from_version": from_version,
        "to_version": goal.plan_version,
        "preserved_task_ids": list(preserved_ids),
        "rescheduled_task_ids": rescheduled_ids,
        "old_schedule": old_schedule,
        "new_schedule": new_schedule,
        "adjusted_daily_hours": goal.available_hours_per_day,
        "start_date": start_date.isoformat(),
        "remaining_days": remaining_days,
    }


def save_replanning_history(ctx: ToolContext, args: SaveReplanningHistoryArgs) -> Dict[str, Any]:
    record = ReplanningHistory(
        goal_id=args.goal_id,
        from_version=args.from_version,
        to_version=args.to_version,
        reason=args.reason,
        trigger_message=args.trigger_message,
        detected_problem=args.detected_problem,
        preserved_task_ids_json=safe_json_dumps(args.preserved_task_ids),
        rescheduled_task_ids_json=safe_json_dumps(args.rescheduled_task_ids),
        old_schedule_json=safe_json_dumps(args.old_schedule),
        new_schedule_json=safe_json_dumps(args.new_schedule),
        explanation=args.explanation,
        approved=True,
    )
    ctx.db.add(record)
    ctx.db.commit()
    ctx.db.refresh(record)
    return {
        "replanning_id": record.id,
        "goal_id": record.goal_id,
        "from_version": record.from_version,
        "to_version": record.to_version,
        "created_at": record.created_at.isoformat(),
    }
