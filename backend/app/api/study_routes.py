from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Goal, QuizResult, StudyMaterial, User
from app.auth import get_current_user, get_owned_goal
from app.schemas import StudyEvaluateRequest, StudyNotesRequest, StudyQuizRequest
from app.services.gemini_client import GeminiClientService
from app.tools.context import ToolContext
from app.tools.registry import tool_registry
from app.utils.serializers import safe_json_loads


router = APIRouter(prefix="/api/study", tags=["Study Assistant"])


@router.post("/notes")
def create_study_notes(
    payload: StudyNotesRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.goal_id:
        get_owned_goal(db, user, payload.goal_id)
    gemini = GeminiClientService()
    ctx = ToolContext(
        db=db,
        gemini=gemini,
        user_id=user.id,
        goal_id=payload.goal_id,
        task_id=payload.task_id,
    )
    tool_map = {
        "notes": "generate_study_notes",
        "explanation": "explain_topic",
        "practice_questions": "generate_practice_questions",
    }
    tool_name = tool_map[payload.mode]
    res = tool_registry.execute_tool(
        ctx,
        tool_name,
        {
            "topic": payload.topic,
            "goal_id": payload.goal_id,
            "task_id": payload.task_id,
            "focus_weak_area": payload.focus_weak_area,
        },
        stage="ACT",
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res.get("error", "Failed to generate study notes."))
    return res["output"]


@router.post("/quiz")
def create_study_quiz(
    payload: StudyQuizRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.goal_id:
        get_owned_goal(db, user, payload.goal_id)
    gemini = GeminiClientService()
    ctx = ToolContext(
        db=db,
        gemini=gemini,
        user_id=user.id,
        goal_id=payload.goal_id,
        task_id=payload.task_id,
    )
    res = tool_registry.execute_tool(
        ctx,
        "generate_quiz",
        {
            "topic": payload.topic,
            "goal_id": payload.goal_id,
            "task_id": payload.task_id,
            "num_questions": payload.num_questions,
            "difficulty": payload.difficulty,
        },
        stage="ACT",
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res.get("error", "Failed to generate quiz."))
    return res["output"]


@router.post("/evaluate")
def evaluate_study_quiz(
    payload: StudyEvaluateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    gemini = GeminiClientService()
    ctx = ToolContext(db=db, gemini=gemini, user_id=user.id)
    res = tool_registry.execute_tool(
        ctx,
        "evaluate_quiz_answers",
        {
            "quiz_id": payload.quiz_id,
            "answers": payload.answers,
        },
        stage="VERIFY",
    )
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error", "Failed to evaluate quiz."))
    return res["output"]


@router.get("/materials")
def list_study_materials(
    goal_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(StudyMaterial).join(Goal, StudyMaterial.goal_id == Goal.id).filter(Goal.user_id == user.id)
    if goal_id:
        q = q.filter(StudyMaterial.goal_id == goal_id)
    items = q.order_by(StudyMaterial.created_at.desc()).limit(30).all()
    return {
        "materials": [
            {
                "id": m.id,
                "goal_id": m.goal_id,
                "task_id": m.task_id,
                "topic": m.topic,
                "material_type": m.material_type,
                "content_markdown": m.content_markdown,
                "created_at": m.created_at.isoformat(),
            }
            for m in items
        ]
    }


@router.get("/quizzes")
def list_quizzes(
    goal_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(QuizResult).join(Goal, QuizResult.goal_id == Goal.id).filter(Goal.user_id == user.id)
    if goal_id:
        q = q.filter(QuizResult.goal_id == goal_id)
    items = q.order_by(QuizResult.created_at.desc()).limit(20).all()
    return {
        "quizzes": [
            {
                "id": qr.id,
                "goal_id": qr.goal_id,
                "task_id": qr.task_id,
                "topic": qr.topic,
                "questions": safe_json_loads(qr.questions_json, []),
                "evaluation": safe_json_loads(qr.evaluation_json, {}),
                "score": qr.score,
                "max_score": qr.max_score,
                "status": qr.status,
                "created_at": qr.created_at.isoformat(),
            }
            for qr in items
        ]
    }
