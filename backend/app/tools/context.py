from dataclasses import dataclass
from typing import Optional
from sqlalchemy.orm import Session

from app.models import User
from app.services.gemini_client import GeminiClientService


@dataclass
class ToolContext:
    db: Session
    gemini: GeminiClientService
    user_id: str
    run_id: Optional[str] = None
    goal_id: Optional[str] = None
    task_id: Optional[str] = None


def ensure_default_user(db: Session) -> User:
    user = db.query(User).order_by(User.created_at.asc()).first()
    if not user:
        user = User(
            id="usr_default",
            name="Alex Student",
            email="alex@neuronova.edu",
            daily_study_hours=3.0,
            preferred_study_style="active_recall",
            weak_subjects_json="[]",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user
