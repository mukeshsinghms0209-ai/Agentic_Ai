from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import AgentActivity, Goal, ReplanningHistory, Schedule, Task, TaskDependency, User, UserMemory
from app.auth import get_current_user, get_owned_goal
from app.schemas import GoalCreateRequest, TaskCreateRequest, TaskUpdateRequest
from app.services.gemini_client import GeminiClientService
from app.tools.context import ToolContext
from app.tools.registry import tool_registry
from app.utils.serializers import (
    PRIORITY_SCORE_MAP,
    safe_json_dumps,
    safe_json_loads,
    serialize_goal,
    serialize_schedule_day,
    serialize_task,
)


router = APIRouter(prefix="/api", tags=["Workspace"])


@router.get("/goals")
def list_goals(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Goal).filter(Goal.user_id == user.id)
    if status:
        query = query.filter(Goal.status == status)
    goals = query.order_by(Goal.created_at.desc()).all()
    return {"goals": [serialize_goal(g) for g in goals]}


@router.post("/goals", status_code=201)
def create_goal(
    payload: GoalCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = Goal(
        user_id=user.id,
        title=payload.title,
        raw_instruction=payload.raw_instruction,
        subject=payload.subject,
        topics_json=safe_json_dumps(payload.topics),
        weak_areas_json=safe_json_dumps(payload.weak_areas),
        constraints_json=safe_json_dumps(payload.constraints),
        deadline=payload.deadline,
        available_hours_per_day=payload.available_hours_per_day,
        status="APPROVED",
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return {"goal": serialize_goal(goal)}


@router.get("/tasks")
def list_tasks(
    goal_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Task).join(Goal).filter(Goal.user_id == user.id)
    if goal_id:
        query = query.filter(Task.goal_id == goal_id)
    if status:
        query = query.filter(Task.status == status)
    tasks = query.order_by(Task.order_index.asc(), Task.priority_score.desc()).all()
    return {"tasks": [serialize_task(t) for t in tasks]}


@router.post("/tasks", status_code=201)
def create_task(
    payload: TaskCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = get_owned_goal(db, user, payload.goal_id)

    task = Task(
        goal_id=goal.id,
        title=payload.title,
        description=payload.description,
        topic=payload.topic,
        priority=payload.priority,
        priority_score=PRIORITY_SCORE_MAP.get(payload.priority, 55),
        estimated_duration_minutes=payload.estimated_duration_minutes,
        due_date=payload.due_date or goal.deadline,
        scheduled_date=payload.scheduled_date,
        status="PENDING",
        execution_type=payload.execution_type,
        assigned_tool=payload.assigned_tool,
        plan_version=goal.plan_version,
    )
    db.add(task)
    db.flush()

    for dep_id in payload.depends_on:
        dep_exists = db.query(Task).filter(Task.id == dep_id).first()
        if dep_exists and dep_id != task.id:
            db.add(TaskDependency(task_id=task.id, depends_on_task_id=dep_id))

    db.commit()
    db.refresh(task)
    return {"task": serialize_task(task)}


@router.patch("/tasks/{task_id}")
def update_task(
    task_id: str,
    payload: TaskUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task = db.query(Task).join(Goal).filter(Task.id == task_id, Goal.user_id == user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    if payload.title is not None:
        task.title = payload.title
    if payload.description is not None:
        task.description = payload.description
    if payload.topic is not None:
        task.topic = payload.topic
    if payload.priority is not None:
        task.priority = payload.priority
        task.priority_score = PRIORITY_SCORE_MAP.get(payload.priority, 55)
    if payload.estimated_duration_minutes is not None:
        task.estimated_duration_minutes = payload.estimated_duration_minutes
    if payload.due_date is not None:
        task.due_date = payload.due_date
    if payload.scheduled_date is not None:
        task.scheduled_date = payload.scheduled_date
    if payload.execution_type is not None:
        task.execution_type = payload.execution_type
    if payload.student_completed is not None:
        task.student_completed = payload.student_completed
        if payload.student_completed and task.execution_type == "STUDENT_TASK":
            task.status = "DONE"
    if payload.status is not None:
        task.status = payload.status
    if payload.retry:
        task.status = "PENDING"
        task.last_error = None
    if payload.depends_on is not None:
        db.query(TaskDependency).filter(TaskDependency.task_id == task.id).delete()
        for dep_id in payload.depends_on:
            if dep_id != task.id:
                db.add(TaskDependency(task_id=task.id, depends_on_task_id=dep_id))

    db.commit()
    db.refresh(task)
    return {"task": serialize_task(task)}


@router.get("/schedule")
def get_schedule(
    goal_id: Optional[str] = Query(default=None),
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Schedule).join(Goal).filter(Goal.user_id == user.id)
    if goal_id:
        query = query.filter(Schedule.goal_id == goal_id)
    if not include_inactive:
        query = query.filter(Schedule.is_active == True)  # noqa: E712
    schedules = query.order_by(Schedule.plan_version.desc(), Schedule.day_number.asc()).all()
    return {"schedule": [serialize_schedule_day(s) for s in schedules]}


@router.get("/history")
def get_history(
    goal_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goals = db.query(Goal).filter(Goal.user_id == user.id).order_by(Goal.created_at.desc()).all()
    completed_tasks = db.query(Task).join(Goal).filter(Goal.user_id == user.id).filter(
        (Task.status == "DONE") | (Task.student_completed == True)  # noqa: E712
    ).order_by(Task.updated_at.desc()).all()

    replan_q = db.query(ReplanningHistory).join(Goal).filter(Goal.user_id == user.id)
    if goal_id:
        replan_q = replan_q.filter(ReplanningHistory.goal_id == goal_id)
    replans = replan_q.order_by(ReplanningHistory.created_at.desc()).all()

    act_q = db.query(AgentActivity).join(Goal).filter(Goal.user_id == user.id)
    if goal_id:
        act_q = act_q.filter(AgentActivity.goal_id == goal_id)
    activities = act_q.order_by(AgentActivity.created_at.desc()).limit(50).all()

    memories = db.query(UserMemory).filter(UserMemory.user_id == user.id).order_by(UserMemory.updated_at.desc()).all()

    return {
        "goals": [serialize_goal(g) for g in goals],
        "completed_tasks": [serialize_task(t) for t in completed_tasks],
        "replanning_history": [
            {
                "id": r.id,
                "goal_id": r.goal_id,
                "from_version": r.from_version,
                "to_version": r.to_version,
                "reason": r.reason,
                "trigger_message": r.trigger_message,
                "detected_problem": r.detected_problem,
                "preserved_task_ids": safe_json_loads(r.preserved_task_ids_json, []),
                "rescheduled_task_ids": safe_json_loads(r.rescheduled_task_ids_json, []),
                "old_schedule": safe_json_loads(r.old_schedule_json, []),
                "new_schedule": safe_json_loads(r.new_schedule_json, []),
                "explanation": r.explanation,
                "created_at": r.created_at.isoformat(),
            }
            for r in replans
        ],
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
        "user_memory": [
            {
                "id": m.id,
                "memory_type": m.memory_type,
                "key": m.key,
                "value": m.value,
                "confidence": m.confidence,
                "updated_at": m.updated_at.isoformat(),
            }
            for m in memories
        ],
        "user_profile": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "daily_study_hours": user.daily_study_hours,
            "preferred_study_style": user.preferred_study_style,
        },
    }


@router.get("/dashboard/metrics")
def get_dashboard_metrics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    gemini = GeminiClientService()
    return orchestrator.monitoring_agent.get_dashboard_metrics(db, gemini, user.id)
