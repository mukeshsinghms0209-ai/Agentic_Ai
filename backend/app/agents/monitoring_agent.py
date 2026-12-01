from datetime import date, timedelta
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models import AgentActivity, Goal, Task
from app.services.gemini_client import GeminiClientService


class MonitoringAgent:
    """Monitoring Module: Computes user-scoped dashboard KPIs, weekly trends, deadlines, and AI recommendations."""

    def get_dashboard_metrics(self, db: Session, gemini: GeminiClientService, user_id: str) -> Dict[str, Any]:
        goals = (
            db.query(Goal)
            .filter(Goal.user_id == user_id)
            .order_by(Goal.created_at.desc())
            .all()
        )
        goal_ids = [g.id for g in goals]
        tasks = (
            db.query(Task).filter(Task.goal_id.in_(goal_ids)).all()
            if goal_ids
            else []
        )
        today = date.today()

        active_goals = [g for g in goals if g.status in ("APPROVED", "IN_PROGRESS", "PENDING_APPROVAL", "PAUSED")]
        completed_tasks = [t for t in tasks if t.status == "DONE"]
        student_completed_tasks = [t for t in tasks if t.student_completed]
        pending_tasks = [t for t in tasks if t.status in ("PENDING", "BLOCKED", "RUNNING")]
        failed_tasks = [t for t in tasks if t.status == "FAILED"]
        overdue_tasks = [t for t in tasks if t.due_date < today and t.status != "DONE"]

        total_tasks = len(tasks)
        ai_pct = round((len(completed_tasks) / total_tasks) * 100.0, 1) if total_tasks else 0.0
        student_pct = round((len(student_completed_tasks) / total_tasks) * 100.0, 1) if total_tasks else 0.0

        # Weekly progress chart (7-day window centered around today)
        weekly_chart: List[Dict[str, Any]] = []
        for offset in range(-2, 5):
            day = today + timedelta(days=offset)
            day_tasks = [t for t in tasks if t.scheduled_date == day]
            planned_hrs = round(sum(t.estimated_duration_minutes for t in day_tasks) / 60.0, 2)
            completed_hrs = round(sum(t.estimated_duration_minutes for t in day_tasks if t.status == "DONE") / 60.0, 2)
            weekly_chart.append(
                {
                    "date": day.isoformat(),
                    "label": day.strftime("%a %d"),
                    "planned_hours": planned_hrs,
                    "completed_hours": completed_hrs,
                    "task_count": len(day_tasks),
                }
            )

        upcoming_deadlines = [
            {
                "goal_id": g.id,
                "title": g.title,
                "subject": g.subject,
                "deadline": g.deadline.isoformat(),
                "days_left": (g.deadline - today).days,
                "status": g.status,
                "plan_version": g.plan_version,
            }
            for g in sorted(goals, key=lambda x: x.deadline)[:5]
        ]

        recent_activities = (
            db.query(AgentActivity)
            .filter(AgentActivity.goal_id.in_(goal_ids))
            .order_by(AgentActivity.created_at.desc())
            .limit(8)
            .all()
            if goal_ids
            else []
        )

        # Recommendations grounded in real user DB state
        recommendations: List[str] = []
        if not goals:
            recommendations.append("Create your first academic goal in the AI Command Center to generate a structured study plan.")
        if any(g.status == "PENDING_APPROVAL" for g in goals):
            recommendations.append("You have a generated study plan awaiting approval in Smart Planner.")
        if overdue_tasks:
            recommendations.append(f"{len(overdue_tasks)} task(s) are overdue. Trigger Autonomous Replanning to rebalance your schedule.")
        if failed_tasks:
            recommendations.append(f"{len(failed_tasks)} task(s) failed execution. Check Agent Activity Center or retry them.")
        unconfirmed = [t for t in completed_tasks if not t.student_completed]
        if unconfirmed:
            recommendations.append(f"AI prepared study materials for {len(unconfirmed)} task(s) — review them and confirm mastery in Tasks.")
        if not recommendations:
            recommendations.append("All active tasks are on track. Keep following today's scheduled blocks.")

        status_breakdown: Dict[str, int] = {"PENDING": 0, "RUNNING": 0, "DONE": 0, "FAILED": 0, "BLOCKED": 0}
        for t in tasks:
            status_breakdown[t.status] = status_breakdown.get(t.status, 0) + 1
        risk_level = "LOW"
        if status_breakdown["FAILED"] > 0 or len(overdue_tasks) > 0:
            risk_level = "HIGH"
        elif status_breakdown["BLOCKED"] > 0:
            risk_level = "MEDIUM"

        progress_analysis = {
            "goal_id": None,
            "total_tasks": total_tasks,
            "ai_completed_tasks": len(completed_tasks),
            "student_completed_tasks": len(student_completed_tasks),
            "ai_completion_percentage": ai_pct,
            "student_completion_percentage": student_pct,
            "status_breakdown": status_breakdown,
            "overdue_tasks": len(overdue_tasks),
            "risk_level": risk_level,
        }

        return {
            "kpis": {
                "total_goals": len(goals),
                "active_goals": len(active_goals),
                "total_tasks": total_tasks,
                "completed_tasks": len(completed_tasks),
                "student_completed_tasks": len(student_completed_tasks),
                "pending_tasks": len(pending_tasks),
                "overdue_tasks": len(overdue_tasks),
                "failed_tasks": len(failed_tasks),
                "completion_percentage": ai_pct,
                "student_completion_percentage": student_pct,
            },
            "weekly_chart": weekly_chart,
            "upcoming_deadlines": upcoming_deadlines,
            "recent_activity": [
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
                for a in recent_activities
            ],
            "recommendations": recommendations,
            "progress_analysis": progress_analysis,
            "gemini_configured": gemini.is_configured(),
            "gemini_model": gemini.model,
        }
