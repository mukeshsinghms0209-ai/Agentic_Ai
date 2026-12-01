from datetime import date
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models import AgentActivity, Goal, Task, TaskDependency, ToolExecution
from app.tools.context import ToolContext
from app.utils.serializers import PRIORITY_SCORE_MAP, safe_json_loads, serialize_task


class CreateTaskArgs(BaseModel):
    goal_id: str
    title: str = Field(..., min_length=2)
    description: str = ""
    topic: str = "General"
    priority: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    estimated_duration_minutes: int = Field(default=60, ge=10, le=480)
    due_date: Optional[str] = None
    scheduled_date: Optional[str] = None
    execution_type: Literal["AI_EXECUTABLE", "STUDENT_TASK", "HYBRID"] = "AI_EXECUTABLE"
    assigned_tool: Optional[str] = None
    depends_on: List[str] = Field(default_factory=list)
    order_index: int = 0


class GetTasksArgs(BaseModel):
    goal_id: Optional[str] = None
    status: Optional[str] = None


class UpdateTaskArgs(BaseModel):
    task_id: str
    title: Optional[str] = None
    description: Optional[str] = None
    topic: Optional[str] = None
    priority: Optional[Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]] = None
    estimated_duration_minutes: Optional[int] = Field(default=None, ge=10, le=480)
    due_date: Optional[str] = None
    scheduled_date: Optional[str] = None
    execution_type: Optional[Literal["AI_EXECUTABLE", "STUDENT_TASK", "HYBRID"]] = None
    student_completed: Optional[bool] = None


class UpdateTaskStatusArgs(BaseModel):
    task_id: str
    status: Literal["PENDING", "RUNNING", "DONE", "FAILED", "BLOCKED"]
    ai_action_completed: Optional[bool] = None
    student_completed: Optional[bool] = None
    last_error: Optional[str] = None


class GetTaskHistoryArgs(BaseModel):
    task_id: str


def create_task(ctx: ToolContext, args: CreateTaskArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"created": False, "error": f"Goal '{args.goal_id}' not found."}

    due = date.fromisoformat(args.due_date) if args.due_date else goal.deadline
    sched = date.fromisoformat(args.scheduled_date) if args.scheduled_date else None
    task = Task(
        goal_id=goal.id,
        title=args.title,
        description=args.description,
        topic=args.topic,
        priority=args.priority,
        priority_score=PRIORITY_SCORE_MAP.get(args.priority, 55),
        estimated_duration_minutes=args.estimated_duration_minutes,
        due_date=due,
        scheduled_date=sched,
        status="PENDING",
        execution_type=args.execution_type,
        assigned_tool=args.assigned_tool,
        plan_version=goal.plan_version,
        order_index=args.order_index,
    )
    ctx.db.add(task)
    ctx.db.flush()

    for dep_id in args.depends_on:
        dep_exists = ctx.db.query(Task).filter(Task.id == dep_id).first()
        if dep_exists and dep_id != task.id:
            ctx.db.add(TaskDependency(task_id=task.id, depends_on_task_id=dep_id))

    ctx.db.commit()
    ctx.db.refresh(task)
    return {"created": True, "task": serialize_task(task)}


def get_tasks(ctx: ToolContext, args: GetTasksArgs) -> Dict[str, Any]:
    query = ctx.db.query(Task)
    if args.goal_id:
        query = query.filter(Task.goal_id == args.goal_id)
    if args.status:
        query = query.filter(Task.status == args.status)
    tasks = query.order_by(Task.order_index.asc(), Task.priority_score.desc()).all()
    return {"count": len(tasks), "tasks": [serialize_task(t) for t in tasks]}


def update_task(ctx: ToolContext, args: UpdateTaskArgs) -> Dict[str, Any]:
    task = ctx.db.query(Task).filter(Task.id == args.task_id).first()
    if not task:
        return {"updated": False, "error": f"Task '{args.task_id}' not found."}
    if args.title is not None:
        task.title = args.title
    if args.description is not None:
        task.description = args.description
    if args.topic is not None:
        task.topic = args.topic
    if args.priority is not None:
        task.priority = args.priority
        task.priority_score = PRIORITY_SCORE_MAP.get(args.priority, 55)
    if args.estimated_duration_minutes is not None:
        task.estimated_duration_minutes = args.estimated_duration_minutes
    if args.due_date is not None:
        task.due_date = date.fromisoformat(args.due_date)
    if args.scheduled_date is not None:
        task.scheduled_date = date.fromisoformat(args.scheduled_date)
    if args.execution_type is not None:
        task.execution_type = args.execution_type
    if args.student_completed is not None:
        task.student_completed = args.student_completed
    ctx.db.commit()
    ctx.db.refresh(task)
    return {"updated": True, "task": serialize_task(task)}


def update_task_status(ctx: ToolContext, args: UpdateTaskStatusArgs) -> Dict[str, Any]:
    task = ctx.db.query(Task).filter(Task.id == args.task_id).first()
    if not task:
        return {"updated": False, "error": f"Task '{args.task_id}' not found."}
    previous_status = task.status
    task.status = args.status
    if args.ai_action_completed is not None:
        task.ai_action_completed = args.ai_action_completed
    if args.student_completed is not None:
        task.student_completed = args.student_completed
    if args.last_error is not None:
        task.last_error = args.last_error
    elif args.status == "DONE":
        task.last_error = None
    ctx.db.commit()
    ctx.db.refresh(task)
    return {
        "updated": True,
        "previous_status": previous_status,
        "new_status": task.status,
        "task": serialize_task(task),
    }


def get_task_history(ctx: ToolContext, args: GetTaskHistoryArgs) -> Dict[str, Any]:
    task = ctx.db.query(Task).filter(Task.id == args.task_id).first()
    if not task:
        return {"found": False, "error": f"Task '{args.task_id}' not found."}
    activities = (
        ctx.db.query(AgentActivity)
        .filter(AgentActivity.task_id == args.task_id)
        .order_by(AgentActivity.created_at.asc())
        .all()
    )
    tool_execs = (
        ctx.db.query(ToolExecution)
        .filter(ToolExecution.task_id == args.task_id)
        .order_by(ToolExecution.created_at.asc())
        .all()
    )
    return {
        "found": True,
        "task": serialize_task(task),
        "activities": [
            {
                "id": a.id,
                "stage": a.stage,
                "event_type": a.event_type,
                "title": a.title,
                "detail": a.detail,
                "tool_name": a.tool_name,
                "success": a.success,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
        "tool_executions": [
            {
                "id": te.id,
                "tool_name": te.tool_name,
                "arguments": safe_json_loads(te.arguments_json, {}),
                "verified": te.verified,
                "success": te.success,
                "duration_ms": te.duration_ms,
                "created_at": te.created_at.isoformat(),
            }
            for te in tool_execs
        ],
    }
