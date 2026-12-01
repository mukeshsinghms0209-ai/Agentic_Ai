from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models import AgentActivity
from app.utils.serializers import safe_json_dumps


def log_activity(
    db: Session,
    *,
    stage: str,
    event_type: str,
    title: str,
    detail: str = "",
    run_id: Optional[str] = None,
    goal_id: Optional[str] = None,
    task_id: Optional[str] = None,
    tool_name: Optional[str] = None,
    input_data: Any = None,
    output_data: Any = None,
    duration_ms: int = 0,
    success: bool = True,
) -> AgentActivity:
    entry = AgentActivity(
        run_id=run_id,
        goal_id=goal_id,
        task_id=task_id,
        stage=stage,
        event_type=event_type,
        title=title,
        detail=detail,
        tool_name=tool_name,
        input_json=safe_json_dumps(input_data if input_data is not None else {}),
        output_json=safe_json_dumps(output_data if output_data is not None else {}),
        duration_ms=duration_ms,
        success=success,
    )
    db.add(entry)
    db.flush()
    return entry
