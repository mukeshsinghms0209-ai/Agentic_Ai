from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models import Goal
from app.tools.context import ToolContext
from app.utils.serializers import safe_json_dumps, serialize_goal


class CreateGoalArgs(BaseModel):
    title: str = Field(..., min_length=2)
    raw_instruction: str = Field(..., min_length=2)
    subject: str = "General"
    topics: List[str] = Field(default_factory=list)
    weak_areas: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    deadline: Optional[str] = None
    available_hours_per_day: float = Field(default=3.0, gt=0, le=16)
    status: str = "PENDING_APPROVAL"
    agent_reasoning: str = ""


class GetGoalArgs(BaseModel):
    goal_id: str


class UpdateGoalArgs(BaseModel):
    goal_id: str
    title: Optional[str] = None
    status: Optional[str] = None
    available_hours_per_day: Optional[float] = Field(default=None, gt=0, le=16)
    deadline: Optional[str] = None
    total_estimated_hours: Optional[float] = None
    plan_version: Optional[int] = None
    agent_reasoning: Optional[str] = None


class ListGoalsArgs(BaseModel):
    status: Optional[str] = None


def create_goal(ctx: ToolContext, args: CreateGoalArgs) -> Dict[str, Any]:
    parsed_deadline = date.fromisoformat(args.deadline) if args.deadline else (date.today() + timedelta(days=5))
    goal = Goal(
        user_id=ctx.user_id,
        title=args.title,
        raw_instruction=args.raw_instruction,
        subject=args.subject,
        topics_json=safe_json_dumps(args.topics),
        weak_areas_json=safe_json_dumps(args.weak_areas),
        constraints_json=safe_json_dumps(args.constraints),
        deadline=parsed_deadline,
        available_hours_per_day=args.available_hours_per_day,
        status=args.status,
        agent_reasoning=args.agent_reasoning,
    )
    ctx.db.add(goal)
    ctx.db.commit()
    ctx.db.refresh(goal)
    return {"goal": serialize_goal(goal), "created": True}


def get_goal(ctx: ToolContext, args: GetGoalArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"found": False, "error": f"Goal '{args.goal_id}' not found."}
    return {"found": True, "goal": serialize_goal(goal)}


def update_goal(ctx: ToolContext, args: UpdateGoalArgs) -> Dict[str, Any]:
    goal = ctx.db.query(Goal).filter(Goal.id == args.goal_id).first()
    if not goal:
        return {"updated": False, "error": f"Goal '{args.goal_id}' not found."}
    if args.title is not None:
        goal.title = args.title
    if args.status is not None:
        goal.status = args.status
    if args.available_hours_per_day is not None:
        goal.available_hours_per_day = args.available_hours_per_day
    if args.deadline is not None:
        goal.deadline = date.fromisoformat(args.deadline)
    if args.total_estimated_hours is not None:
        goal.total_estimated_hours = args.total_estimated_hours
    if args.plan_version is not None:
        goal.plan_version = args.plan_version
    if args.agent_reasoning is not None:
        goal.agent_reasoning = args.agent_reasoning
    ctx.db.commit()
    ctx.db.refresh(goal)
    return {"updated": True, "goal": serialize_goal(goal)}


def list_goals(ctx: ToolContext, args: ListGoalsArgs) -> Dict[str, Any]:
    query = ctx.db.query(Goal)
    if args.status:
        query = query.filter(Goal.status == args.status)
    goals = query.order_by(Goal.created_at.desc()).all()
    return {"count": len(goals), "goals": [serialize_goal(g) for g in goals]}
