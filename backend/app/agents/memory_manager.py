from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import Goal, UserMemory


class MemoryManager:
    """Persistent memory module retrieving and storing student preferences, weak areas, and outcomes."""

    def store_memory(
        self,
        db: Session,
        *,
        user_id: str,
        memory_type: str,
        key: str,
        value: str,
        goal_id: Optional[str] = None,
        confidence: float = 0.85,
    ) -> UserMemory:
        existing = (
            db.query(UserMemory)
            .filter(
                UserMemory.user_id == user_id,
                UserMemory.memory_type == memory_type,
                UserMemory.key == key,
            )
            .first()
        )
        if existing:
            existing.value = value
            existing.goal_id = goal_id or existing.goal_id
            existing.confidence = confidence
            db.commit()
            db.refresh(existing)
            return existing

        mem = UserMemory(
            user_id=user_id,
            goal_id=goal_id,
            memory_type=memory_type,
            key=key,
            value=value,
            confidence=confidence,
        )
        db.add(mem)
        db.commit()
        db.refresh(mem)
        return mem

    def recall_memories(self, db: Session, user_id: str, limit: int = 15) -> List[Dict[str, Any]]:
        rows = (
            db.query(UserMemory)
            .filter(UserMemory.user_id == user_id)
            .order_by(UserMemory.updated_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r.id,
                "memory_type": r.memory_type,
                "key": r.key,
                "value": r.value,
                "confidence": r.confidence,
                "goal_id": r.goal_id,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]

    def record_goal_memories(self, db: Session, goal: Goal, weak_areas: List[str], constraints: List[str]) -> None:
        self.store_memory(
            db,
            user_id=goal.user_id,
            goal_id=goal.id,
            memory_type="PREFERENCE",
            key="daily_study_hours",
            value=f"{goal.available_hours_per_day} hours/day",
            confidence=0.95,
        )
        for area in weak_areas:
            clean = area.strip()
            if clean:
                self.store_memory(
                    db,
                    user_id=goal.user_id,
                    goal_id=goal.id,
                    memory_type="WEAK_AREA",
                    key=f"{goal.subject.lower()}:{clean.lower()}",
                    value=f"Weak area in {goal.subject}: {clean}",
                    confidence=0.9,
                )
        for constraint in constraints:
            clean = constraint.strip()
            if clean:
                self.store_memory(
                    db,
                    user_id=goal.user_id,
                    goal_id=goal.id,
                    memory_type="CONSTRAINT",
                    key=f"constraint:{clean[:40].lower()}",
                    value=clean,
                    confidence=0.85,
                )
