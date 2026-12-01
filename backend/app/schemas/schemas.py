from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


TaskStatus = Literal["PENDING", "RUNNING", "DONE", "FAILED", "BLOCKED"]
TaskPriority = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
ExecutionType = Literal["AI_EXECUTABLE", "STUDENT_TASK", "HYBRID"]


# ---------- Goals & Tasks ----------

class GoalCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    raw_instruction: str = Field(..., min_length=3)
    subject: str = "General"
    topics: List[str] = Field(default_factory=list)
    weak_areas: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    deadline: date
    available_hours_per_day: float = Field(default=3.0, gt=0, le=16)


class GoalResponse(BaseModel):
    id: str
    user_id: str
    title: str
    raw_instruction: str
    subject: str
    topics: List[str]
    weak_areas: List[str]
    constraints: List[str]
    priorities: Dict[str, Any]
    deadline: date
    available_hours_per_day: float
    total_estimated_hours: float
    status: str
    plan_version: int
    clarification_needed: bool
    clarification_questions: List[str]
    agent_reasoning: str
    created_at: datetime
    updated_at: datetime


class TaskCreateRequest(BaseModel):
    goal_id: str
    title: str = Field(..., min_length=2, max_length=255)
    description: str = ""
    topic: str = "General"
    priority: TaskPriority = "MEDIUM"
    estimated_duration_minutes: int = Field(default=60, ge=10, le=480)
    due_date: Optional[date] = None
    scheduled_date: Optional[date] = None
    execution_type: ExecutionType = "AI_EXECUTABLE"
    assigned_tool: Optional[str] = None
    depends_on: List[str] = Field(default_factory=list)


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = None
    topic: Optional[str] = None
    priority: Optional[TaskPriority] = None
    estimated_duration_minutes: Optional[int] = Field(default=None, ge=10, le=480)
    due_date: Optional[date] = None
    scheduled_date: Optional[date] = None
    status: Optional[TaskStatus] = None
    execution_type: Optional[ExecutionType] = None
    student_completed: Optional[bool] = None
    retry: Optional[bool] = None
    depends_on: Optional[List[str]] = None


class TaskResponse(BaseModel):
    id: str
    goal_id: str
    title: str
    description: str
    topic: str
    priority: str
    priority_score: int
    estimated_duration_minutes: int
    due_date: date
    scheduled_date: Optional[date]
    status: str
    execution_type: str
    assigned_tool: Optional[str]
    ai_action_completed: bool
    student_completed: bool
    retry_count: int
    max_retries: int
    last_error: Optional[str]
    plan_version: int
    order_index: int
    is_preserved: bool
    depends_on: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ---------- Schedules ----------

class ScheduleItem(BaseModel):
    task_id: str
    title: str
    topic: str
    priority: str
    duration_minutes: int
    execution_type: str
    status: str
    student_completed: bool = False


class ScheduleDayResponse(BaseModel):
    id: str
    goal_id: str
    plan_version: int
    schedule_date: date
    day_number: int
    allocated_hours: float
    available_hours: float
    items: List[Dict[str, Any]]
    is_active: bool
    notes: str


# ---------- Agent Chat / Plan / Approve / Execute / Replan ----------

class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=2)
    goal_id: Optional[str] = None
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)


class AgentPlanRequest(BaseModel):
    instruction: str = Field(..., min_length=3)
    goal_id: Optional[str] = None
    available_hours_per_day: Optional[float] = Field(default=None, gt=0, le=16)
    deadline_days: Optional[int] = Field(default=None, ge=1, le=365)


class PlanTaskDraft(BaseModel):
    id: Optional[str] = None
    title: str
    description: str = ""
    topic: str = "General"
    priority: TaskPriority = "MEDIUM"
    estimated_duration_minutes: int = Field(default=60, ge=15, le=480)
    due_date: Optional[date] = None
    scheduled_date: Optional[date] = None
    execution_type: ExecutionType = "AI_EXECUTABLE"
    assigned_tool: Optional[str] = None
    depends_on: List[str] = Field(default_factory=list)


class AgentApproveRequest(BaseModel):
    goal_id: str
    available_hours_per_day: Optional[float] = Field(default=None, gt=0, le=16)
    tasks: Optional[List[PlanTaskDraft]] = None


class AgentExecuteRequest(BaseModel):
    goal_id: str
    max_steps: int = Field(default=6, ge=1, le=20)
    task_id: Optional[str] = None


class AgentControlRequest(BaseModel):
    goal_id: str
    run_id: Optional[str] = None


class AgentReplanRequest(BaseModel):
    goal_id: str
    reason: str = Field(..., min_length=3)
    missed_hours: Optional[float] = Field(default=None, ge=0, le=24)
    missed_days: int = Field(default=1, ge=0, le=30)
    new_available_hours_per_day: Optional[float] = Field(default=None, gt=0, le=16)
    auto_approve: bool = True


# ---------- Study Assistant ----------

class StudyNotesRequest(BaseModel):
    topic: str = Field(..., min_length=2)
    goal_id: Optional[str] = None
    task_id: Optional[str] = None
    focus_weak_area: bool = False
    mode: Literal["notes", "explanation", "practice_questions"] = "notes"


class StudyQuizRequest(BaseModel):
    topic: str = Field(..., min_length=2)
    goal_id: Optional[str] = None
    task_id: Optional[str] = None
    num_questions: int = Field(default=5, ge=2, le=15)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"


class StudyEvaluateRequest(BaseModel):
    quiz_id: str
    answers: Dict[str, str]
