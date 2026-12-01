from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.helpers import generate_id, utc_now


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: generate_id("usr"))
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Alex Student")
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, default="alex@neuronova.edu")
    daily_study_hours: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    preferred_study_style: Mapped[str] = mapped_column(String(80), nullable=False, default="active_recall")
    weak_subjects_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    goals = relationship("Goal", back_populates="user", cascade="all, delete-orphan")
    memories = relationship("UserMemory", back_populates="user", cascade="all, delete-orphan")


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: generate_id("goal"))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_instruction: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False, default="General")
    topics_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    weak_areas_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    constraints_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    priorities_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    deadline: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    available_hours_per_day: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    total_estimated_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="PENDING_APPROVAL", index=True)
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    clarification_needed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    clarification_questions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    agent_reasoning: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="goals")
    tasks = relationship("Task", back_populates="goal", cascade="all, delete-orphan")
    schedules = relationship("Schedule", back_populates="goal", cascade="all, delete-orphan")
    replanning_records = relationship("ReplanningHistory", back_populates="goal", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="goal", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_goal_status", "goal_id", "status"),
        Index("ix_tasks_goal_version", "goal_id", "plan_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: generate_id("task"))
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    topic: Mapped[str] = mapped_column(String(120), nullable=False, default="General")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM", index=True)
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    execution_type: Mapped[str] = mapped_column(String(30), nullable=False, default="AI_EXECUTABLE")
    assigned_tool: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ai_action_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    student_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_preserved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    goal = relationship("Goal", back_populates="tasks")
    dependencies = relationship(
        "TaskDependency",
        foreign_keys="TaskDependency.task_id",
        back_populates="task",
        cascade="all, delete-orphan",
    )
    dependents = relationship(
        "TaskDependency",
        foreign_keys="TaskDependency.depends_on_task_id",
        back_populates="depends_on_task",
        cascade="all, delete-orphan",
    )


class TaskDependency(Base):
    __tablename__ = "task_dependencies"
    __table_args__ = (
        Index("ix_task_deps_pair", "task_id", "depends_on_task_id", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: generate_id("dep"))
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_task_id: Mapped[str] = mapped_column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    task = relationship("Task", foreign_keys=[task_id], back_populates="dependencies")
    depends_on_task = relationship("Task", foreign_keys=[depends_on_task_id], back_populates="dependents")


class Schedule(Base):
    __tablename__ = "schedules"
    __table_args__ = (
        Index("ix_schedules_goal_version", "goal_id", "plan_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: generate_id("sched"))
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    schedule_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    available_hours: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    items_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    goal = relationship("Goal", back_populates="schedules")
