from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models import Goal, Schedule, Task
from app.tools.context import ToolContext
from app.utils.serializers import safe_json_dumps, safe_json_loads, serialize_schedule_day


class GoalIdArgs(BaseModel):
    goal_id: str


class CalculateAvailableDaysArgs(BaseModel):
    goal_id: str
    start_date: Optional[str] = None


class EstimateTaskDurationArgs(BaseModel):
    topic: str
    is_weak_area: bool = False
    complexity: str = "medium"


class GenerateDailyScheduleArgs(BaseModel):
    goal_id: str
    start_date: Optional[str] = None
    preserve_completed: bool = True


def calculate_available_days(ctx: ToolContext, args: CalculateAvailableDaysArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}
    start = date.fromisoformat(args.start_date) if args.start_date else date.today()
    days = (goal.deadline - start).days + 1
    effective_days = max(days, 1)
    return {
        "goal_id": goal.id,
        "start_date": start.isoformat(),
        "deadline": goal.deadline.isoformat(),
        "raw_days": days,
        "available_days": effective_days,
        "is_past_deadline": days <= 0,
    }


def calculate_remaining_hours(ctx: ToolContext, args: GoalIdArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}
    tasks = ctx.db.query(Task).filter(Task.goal_id == goal.id).all()
    pending_minutes = sum(
        t.estimated_duration_minutes
        for t in tasks
        if t.status != "DONE" or (t.execution_type == "STUDENT_TASK" and not t.student_completed)
    )
    days_left = max((goal.deadline - date.today()).days + 1, 1)
    available_hours = round(days_left * goal.available_hours_per_day, 2)
    required_hours = round(pending_minutes / 60.0, 2)
    return {
        "goal_id": goal.id,
        "days_remaining": days_left,
        "daily_hours_budget": goal.available_hours_per_day,
        "available_hours": available_hours,
        "required_hours": required_hours,
        "surplus_or_deficit_hours": round(available_hours - required_hours, 2),
        "fits_budget": available_hours >= required_hours,
    }


def estimate_task_duration(_ctx: ToolContext, args: EstimateTaskDurationArgs) -> Dict[str, Any]:
    base_map = {"low": 45, "medium": 60, "high": 90}
    minutes = base_map.get(args.complexity.lower(), 60)
    if args.is_weak_area:
        minutes = int(round(minutes * 1.4))
    return {
        "topic": args.topic,
        "is_weak_area": args.is_weak_area,
        "complexity": args.complexity,
        "estimated_duration_minutes": minutes,
    }


def _topological_sort_tasks(tasks: List[Task]) -> List[Task]:
    by_id = {t.id: t for t in tasks}
    in_degree: Dict[str, int] = {t.id: 0 for t in tasks}
    dependents_map: Dict[str, List[str]] = {t.id: [] for t in tasks}

    for t in tasks:
        for dep in (t.dependencies or []):
            if dep.depends_on_task_id in by_id:
                in_degree[t.id] += 1
                dependents_map[dep.depends_on_task_id].append(t.id)

    ready = [t for t in tasks if in_degree[t.id] == 0]
    ready.sort(key=lambda x: (-x.priority_score, x.order_index))
    ordered: List[Task] = []

    while ready:
        current = ready.pop(0)
        ordered.append(current)
        for nxt_id in dependents_map[current.id]:
            in_degree[nxt_id] -= 1
            if in_degree[nxt_id] == 0:
                ready.append(by_id[nxt_id])
        ready.sort(key=lambda x: (-x.priority_score, x.order_index))

    if len(ordered) < len(tasks):
        seen = {t.id for t in ordered}
        remaining = [t for t in tasks if t.id not in seen]
        remaining.sort(key=lambda x: (-x.priority_score, x.order_index))
        ordered.extend(remaining)
    return ordered


def generate_daily_schedule(ctx: ToolContext, args: GenerateDailyScheduleArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}

    start = date.fromisoformat(args.start_date) if args.start_date else date.today()
    if start > goal.deadline:
        start = goal.deadline

    total_days = max((goal.deadline - start).days + 1, 1)
    tasks = ctx.db.query(Task).filter(Task.goal_id == goal.id).all()
    if not tasks:
        return {"goal_id": goal.id, "days": [], "message": "No tasks available to schedule."}

    # Mark existing active schedules inactive
    ctx.db.query(Schedule).filter(
        Schedule.goal_id == goal.id,
        Schedule.is_active == True,  # noqa: E712
    ).update({"is_active": False})

    day_dates = [start + timedelta(days=i) for i in range(total_days)]
    day_minutes_cap = int(round(goal.available_hours_per_day * 60))
    day_buckets: List[Dict[str, Any]] = [
        {
            "day_number": idx + 1,
            "schedule_date": d,
            "allocated_minutes": 0,
            "available_hours": goal.available_hours_per_day,
            "items": [],
        }
        for idx, d in enumerate(day_dates)
    ]

    completed_tasks = [t for t in tasks if args.preserve_completed and t.status == "DONE"]
    unfinished_tasks = [t for t in tasks if t not in completed_tasks]
    ordered_unfinished = _topological_sort_tasks(unfinished_tasks)

    # Keep completed tasks anchored to their existing scheduled date (or day 1) so history stays intact
    for ct in completed_tasks:
        target_bucket = day_buckets[0]
        if ct.scheduled_date:
            for b in day_buckets:
                if b["schedule_date"] == ct.scheduled_date:
                    target_bucket = b
                    break
        target_bucket["items"].append(
            {
                "task_id": ct.id,
                "title": ct.title,
                "topic": ct.topic,
                "priority": ct.priority,
                "duration_minutes": ct.estimated_duration_minutes,
                "execution_type": ct.execution_type,
                "status": ct.status,
                "student_completed": ct.student_completed,
                "preserved": True,
            }
        )

    # Greedy dependency-aware bin packing across available days
    current_day_idx = 0
    for idx, task in enumerate(ordered_unfinished):
        placed = False
        for d_idx in range(current_day_idx, len(day_buckets)):
            bucket = day_buckets[d_idx]
            if bucket["allocated_minutes"] + task.estimated_duration_minutes <= day_minutes_cap or (
                d_idx == len(day_buckets) - 1
            ):
                bucket["allocated_minutes"] += task.estimated_duration_minutes
                bucket["items"].append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "topic": task.topic,
                        "priority": task.priority,
                        "duration_minutes": task.estimated_duration_minutes,
                        "execution_type": task.execution_type,
                        "status": task.status,
                        "student_completed": task.student_completed,
                        "preserved": False,
                    }
                )
                task.scheduled_date = bucket["schedule_date"]
                task.due_date = max(task.due_date, bucket["schedule_date"]) if task.due_date <= goal.deadline else goal.deadline
                task.order_index = idx
                current_day_idx = d_idx
                placed = True
                break
        if not placed:
            last_bucket = day_buckets[-1]
            last_bucket["allocated_minutes"] += task.estimated_duration_minutes
            last_bucket["items"].append(
                {
                    "task_id": task.id,
                    "title": task.title,
                    "topic": task.topic,
                    "priority": task.priority,
                    "duration_minutes": task.estimated_duration_minutes,
                    "execution_type": task.execution_type,
                    "status": task.status,
                    "student_completed": task.student_completed,
                    "preserved": False,
                }
            )
            task.scheduled_date = last_bucket["schedule_date"]

    created_schedules: List[Schedule] = []
    for bucket in day_buckets:
        sched = Schedule(
            goal_id=goal.id,
            plan_version=goal.plan_version,
            schedule_date=bucket["schedule_date"],
            day_number=bucket["day_number"],
            allocated_hours=round(bucket["allocated_minutes"] / 60.0, 2),
            available_hours=bucket["available_hours"],
            items_json=safe_json_dumps(bucket["items"]),
            is_active=True,
            notes=f"Plan v{goal.plan_version} Day {bucket['day_number']}",
        )
        ctx.db.add(sched)
        created_schedules.append(sched)

    total_est = round(sum(t.estimated_duration_minutes for t in tasks) / 60.0, 2)
    goal.total_estimated_hours = total_est
    ctx.db.commit()
    for s in created_schedules:
        ctx.db.refresh(s)

    return {
        "goal_id": goal.id,
        "plan_version": goal.plan_version,
        "days_count": len(created_schedules),
        "total_estimated_hours": total_est,
        "schedule": [serialize_schedule_day(s) for s in created_schedules],
    }


def detect_schedule_conflicts(ctx: ToolContext, args: GoalIdArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"error": f"Goal '{args.goal_id}' not found."}
    schedules = (
        ctx.db.query(Schedule)
        .filter(Schedule.goal_id == goal.id, Schedule.is_active == True)  # noqa: E712
        .order_by(Schedule.day_number.asc())
        .all()
    )
    conflicts = []
    for sched in schedules:
        if sched.allocated_hours > sched.available_hours + 0.05:
            conflicts.append(
                {
                    "type": "OVERALLOCATED_DAY",
                    "schedule_date": sched.schedule_date.isoformat(),
                    "day_number": sched.day_number,
                    "allocated_hours": sched.allocated_hours,
                    "available_hours": sched.available_hours,
                    "excess_hours": round(sched.allocated_hours - sched.available_hours, 2),
                }
            )
    tasks = ctx.db.query(Task).filter(Task.goal_id == goal.id).all()
    for task in tasks:
        if task.due_date > goal.deadline:
            conflicts.append(
                {
                    "type": "TASK_PAST_DEADLINE",
                    "task_id": task.id,
                    "title": task.title,
                    "due_date": task.due_date.isoformat(),
                    "goal_deadline": goal.deadline.isoformat(),
                }
            )
    return {
        "goal_id": goal.id,
        "has_conflicts": len(conflicts) > 0,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
    }


def validate_deadline(ctx: ToolContext, args: GoalIdArgs) -> Dict[str, Any]:
    hours_info = calculate_remaining_hours(ctx, args)
    if "error" in hours_info:
        return hours_info
    feasible = hours_info["fits_budget"] and hours_info["days_remaining"] >= 1
    recommendation = (
        "Schedule fits comfortably within the deadline."
        if feasible
        else f"Shortfall of {abs(hours_info['surplus_or_deficit_hours'])} hours. Consider increasing daily hours or condensing low-priority topics."
    )
    return {
        **hours_info,
        "feasible": feasible,
        "recommendation": recommendation,
    }
