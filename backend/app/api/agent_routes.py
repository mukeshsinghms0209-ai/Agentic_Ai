from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import AgentActivity, AgentRun, Goal, ToolExecution, User
from app.auth import get_current_user, get_owned_goal
from app.schemas import (
    AgentApproveRequest,
    AgentChatRequest,
    AgentControlRequest,
    AgentExecuteRequest,
    AgentPlanRequest,
    AgentReplanRequest,
)
from app.services.gemini_client import GeminiClientService
from app.tools.registry import tool_registry
from app.utils.serializers import safe_json_loads


router = APIRouter(prefix="/api/agent", tags=["Agent"])


def get_gemini_service() -> GeminiClientService:
    return GeminiClientService()


@router.post("/chat")
def agent_chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    if payload.goal_id:
        get_owned_goal(db, user, payload.goal_id)
    return orchestrator.chat(
        db,
        gemini,
        user=user,
        message=payload.message,
        goal_id=payload.goal_id,
        conversation_history=payload.conversation_history,
    )


@router.post("/plan")
def agent_plan(
    payload: AgentPlanRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    return orchestrator.plan_goal(
        db,
        gemini,
        user=user,
        instruction=payload.instruction,
        available_hours_per_day=payload.available_hours_per_day,
        deadline_days=payload.deadline_days,
    )


@router.post("/approve")
def agent_approve(
    payload: AgentApproveRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    edited = [t.model_dump() for t in payload.tasks] if payload.tasks is not None else None
    result = orchestrator.approve_plan(
        db,
        gemini,
        goal_id=payload.goal_id,
        available_hours_per_day=payload.available_hours_per_day,
        edited_tasks=edited,
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.post("/execute")
def agent_execute(
    payload: AgentExecuteRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    result = orchestrator.execute(
        db,
        gemini,
        goal_id=payload.goal_id,
        max_steps=payload.max_steps,
        task_id=payload.task_id,
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.post("/pause")
def agent_pause(
    payload: AgentControlRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    result = orchestrator.control_execution(
        db, gemini, goal_id=payload.goal_id, action="PAUSE", run_id=payload.run_id
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.post("/resume")
def agent_resume(
    payload: AgentControlRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    result = orchestrator.control_execution(
        db, gemini, goal_id=payload.goal_id, action="RESUME", run_id=payload.run_id
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.post("/stop")
def agent_stop(
    payload: AgentControlRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    result = orchestrator.control_execution(
        db, gemini, goal_id=payload.goal_id, action="STOP", run_id=payload.run_id
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.post("/replan")
def agent_replan(
    payload: AgentReplanRequest,
    db: Session = Depends(get_db),
    gemini: GeminiClientService = Depends(get_gemini_service),
    user: User = Depends(get_current_user),
):
    get_owned_goal(db, user, payload.goal_id)
    result = orchestrator.replan(
        db,
        gemini,
        goal_id=payload.goal_id,
        reason=payload.reason,
        missed_days=payload.missed_days,
        missed_hours=payload.missed_hours or 0.0,
        new_available_hours_per_day=payload.new_available_hours_per_day,
    )
    if "error" in result:
        raise HTTPException(status_code=result.get("status_code", 400), detail=result["error"])
    return result


@router.get("/activity")
def get_agent_activity(
    goal_id: Optional[str] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if goal_id:
        get_owned_goal(db, user, goal_id)
    act_q = db.query(AgentActivity).join(Goal, AgentActivity.goal_id == Goal.id).filter(Goal.user_id == user.id)
    tex_q = db.query(ToolExecution).join(Goal, ToolExecution.goal_id == Goal.id).filter(Goal.user_id == user.id)
    run_q = db.query(AgentRun).join(Goal, AgentRun.goal_id == Goal.id).filter(Goal.user_id == user.id)
    if goal_id:
        act_q = act_q.filter(AgentActivity.goal_id == goal_id)
        tex_q = tex_q.filter(ToolExecution.goal_id == goal_id)
        run_q = run_q.filter(AgentRun.goal_id == goal_id)

    activities = act_q.order_by(AgentActivity.created_at.desc()).limit(limit).all()
    tool_execs = tex_q.order_by(ToolExecution.created_at.desc()).limit(limit).all()
    runs = run_q.order_by(AgentRun.started_at.desc()).limit(20).all()

    return {
        "activities": [
            {
                "id": a.id,
                "run_id": a.run_id,
                "goal_id": a.goal_id,
                "task_id": a.task_id,
                "stage": a.stage,
                "event_type": a.event_type,
                "title": a.title,
                "detail": a.detail,
                "tool_name": a.tool_name,
                "input": safe_json_loads(a.input_json, {}),
                "output": safe_json_loads(a.output_json, {}),
                "duration_ms": a.duration_ms,
                "success": a.success,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
        "tool_executions": [
            {
                "id": te.id,
                "run_id": te.run_id,
                "goal_id": te.goal_id,
                "task_id": te.task_id,
                "tool_name": te.tool_name,
                "arguments": safe_json_loads(te.arguments_json, {}),
                "result": safe_json_loads(te.result_json, {}),
                "verified": te.verified,
                "verification_note": te.verification_note,
                "success": te.success,
                "error_message": te.error_message,
                "duration_ms": te.duration_ms,
                "created_at": te.created_at.isoformat(),
            }
            for te in tool_execs
        ],
        "runs": [
            {
                "id": r.id,
                "goal_id": r.goal_id,
                "run_type": r.run_type,
                "current_stage": r.current_stage,
                "status": r.status,
                "steps_executed": r.steps_executed,
                "max_steps": r.max_steps,
                "summary": r.summary,
                "error_message": r.error_message,
                "started_at": r.started_at.isoformat(),
                "ended_at": r.ended_at.isoformat() if r.ended_at else None,
            }
            for r in runs
        ],
        "registered_tools": tool_registry.list_tools(),
    }
