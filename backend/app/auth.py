"""Supabase Auth verification and local profile mapping.

The application data remains in SQLite.  A Supabase Auth user UUID is used as
the SQLite user primary key, so every request is scoped to its authenticated
owner without copying passwords or using a privileged Supabase key.
"""
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services.supabase_client import SupabaseService


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthenticatedUser:
    id: str
    email: str
    name: str
    daily_study_hours: float = 3.0
    preferred_study_style: str = "active_recall"


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in is required.")

    supabase = SupabaseService()
    if not supabase.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Authentication is not configured on the server.",
        )

    try:
        response = httpx.get(
            f"{supabase.url}/auth/v1/user",
            headers={
                "apikey": supabase.publishable_key,
                "Authorization": f"Bearer {credentials.credentials}",
            },
            timeout=8.0,
        )
        if response.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your session is invalid or expired.")
        data: dict[str, Any] = response.json()
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to verify your session.")

    user_id = str(data.get("id") or "")
    email = str(data.get("email") or "")
    if not user_id or not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your authenticated profile is incomplete.")

    metadata = data.get("user_metadata") or {}
    name = str(metadata.get("full_name") or metadata.get("name") or email.split("@", 1)[0])[:120]
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id, email=email, name=name)
        db.add(user)
        db.commit()
        db.refresh(user)
    elif user.email != email or user.name == "Alex Student":
        user.email = email
        if user.name == "Alex Student":
            user.name = name
        db.commit()
        db.refresh(user)
    return user


def get_owned_goal(db: Session, user: User, goal_id: str):
    from app.models import Goal

    goal = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    return goal
