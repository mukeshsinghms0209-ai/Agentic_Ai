from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models import AgentRun, Goal
from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiAPIError, GeminiClientService
from app.tools.context import ToolContext
from app.tools.registry import tool_registry
from app.utils.serializers import serialize_goal


class ReplanningAgent:
    """Stage 8 (Autonomous Replanning): Detects delays, preserves completed work, generates OLD vs NEW schedules."""

    def replan_goal(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        reason: str,
        missed_days: int = 1,
        missed_hours: float = 0.0,
        new_available_hours_per_day: Optional[float] = None,
    ) -> Dict[str, Any]:
        goal = db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            return {"error": f"Goal '{goal_id}' not found.", "status_code": 404}

        run = AgentRun(
            goal_id=goal.id,
            run_type="REPLAN",
            current_stage="REPLAN",
            status="RUNNING",
            max_steps=6,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        log_activity(
            db,
            run_id=run.id,
            goal_id=goal.id,
            stage="REPLAN",
            event_type="REPLAN_TRIGGERED",
            title="Schedule disruption reported",
            detail=reason,
            input_data={"reason": reason, "missed_days": missed_days, "missed_hours": missed_hours},
            success=True,
        )
        db.commit()

        ctx = ToolContext(db=db, gemini=gemini, user_id=goal.user_id, run_id=run.id, goal_id=goal.id)

        # 1. Detect delays & failed tasks via real tools
        delay_res = tool_registry.execute_tool(
            ctx,
            "detect_delays",
            {"goal_id": goal.id, "missed_days": missed_days, "missed_hours": missed_hours},
            stage="REPLAN",
        )
        failed_res = tool_registry.execute_tool(
            ctx,
            "analyze_failed_tasks",
            {"goal_id": goal.id},
            stage="REPLAN",
        )

        # 2. Preserve completed tasks & generate revised schedule
        revised_res = tool_registry.execute_tool(
            ctx,
            "generate_revised_schedule",
            {
                "goal_id": goal.id,
                "reason": reason,
                "missed_days": missed_days,
                "missed_hours": missed_hours,
                "new_available_hours_per_day": new_available_hours_per_day,
            },
            stage="REPLAN",
        )
        revised_out = revised_res.get("output", {})
        if not revised_res.get("success"):
            run.status = "FAILED"
            run.error_message = revised_res.get("error", "Failed to generate revised schedule.")
            db.commit()
            return {"error": run.error_message, "status_code": 500}

        # 3. Ask Gemini to synthesize a clear student-facing explanation of the replanning changes
        explanation = self._explain_replan_changes(
            gemini=gemini,
            goal=goal,
            reason=reason,
            delay_info=delay_res.get("output", {}),
            failed_info=failed_res.get("output", {}),
            revised_info=revised_out,
        )

        detected_problem = (
            f"Reported disruption: '{reason}'. Missed {missed_days} day(s) / {missed_hours}h. "
            f"Remaining workload: {delay_info_hours(delay_res.get('output', {}))}h across "
            f"{revised_out.get('remaining_days', 1)} remaining day(s)."
        )

        # 4. Save replanning history record
        history_res = tool_registry.execute_tool(
            ctx,
            "save_replanning_history",
            {
                "goal_id": goal.id,
                "from_version": revised_out["from_version"],
                "to_version": revised_out["to_version"],
                "reason": reason,
                "trigger_message": reason,
                "detected_problem": detected_problem,
                "preserved_task_ids": revised_out.get("preserved_task_ids", []),
                "rescheduled_task_ids": revised_out.get("rescheduled_task_ids", []),
                "old_schedule": revised_out.get("old_schedule", []),
                "new_schedule": revised_out.get("new_schedule", []),
                "explanation": explanation,
            },
            stage="REPLAN",
        )

        run.status = "COMPLETED"
        run.current_stage = "COMPLETE"
        run.steps_executed = 4
        run.summary = explanation
        log_activity(
            db,
            run_id=run.id,
            goal_id=goal.id,
            stage="COMPLETE",
            event_type="REPLAN_COMPLETED",
            title=f"Rebalanced schedule v{revised_out['from_version']} -> v{revised_out['to_version']}",
            detail=explanation,
            output_data={
                "preserved_count": len(revised_out.get("preserved_task_ids", [])),
                "rescheduled_count": len(revised_out.get("rescheduled_task_ids", [])),
            },
            success=True,
        )
        db.commit()
        db.refresh(goal)

        return {
            "replanning_id": history_res.get("output", {}).get("replanning_id"),
            "goal": serialize_goal(goal),
            "detected_problem": detected_problem,
            "reason": reason,
            "from_version": revised_out["from_version"],
            "to_version": revised_out["to_version"],
            "preserved_task_ids": revised_out.get("preserved_task_ids", []),
            "rescheduled_task_ids": revised_out.get("rescheduled_task_ids", []),
            "old_schedule": revised_out.get("old_schedule", []),
            "new_schedule": revised_out.get("new_schedule", []),
            "explanation": explanation,
            "delay_analysis": delay_res.get("output", {}),
        }

    def _explain_replan_changes(
        self,
        *,
        gemini: GeminiClientService,
        goal: Goal,
        reason: str,
        delay_info: Dict[str, Any],
        failed_info: Dict[str, Any],
        revised_info: Dict[str, Any],
    ) -> str:
        preserved_n = len(revised_info.get("preserved_task_ids", []))
        rescheduled_n = len(revised_info.get("rescheduled_task_ids", []))
        try:
            return gemini.generate_text(
                system_instruction=(
                    "You are DeadlinePilot AI's Replanning Assistant. Explain concisely in 3-4 sentences what changed "
                    "between the old and new schedules, confirming completed work was preserved and weak areas prioritized."
                ),
                prompt=(
                    f"Goal: {goal.title}\n"
                    f"Disruption reason: {reason}\n"
                    f"Delay analysis: {delay_info}\n"
                    f"Failed tasks: {failed_info.get('failed_count', 0)}\n"
                    f"Preserved completed tasks: {preserved_n}\n"
                    f"Rescheduled tasks: {rescheduled_n}\n"
                    f"New daily study budget: {revised_info.get('adjusted_daily_hours')} hrs/day across {revised_info.get('remaining_days')} days."
                ),
                temperature=0.3,
            )
        except GeminiAPIError:
            return (
                f"Preserved {preserved_n} completed task(s) and rebalanced {rescheduled_n} remaining task(s) "
                f"across {revised_info.get('remaining_days')} remaining day(s) at "
                f"{revised_info.get('adjusted_daily_hours')} hrs/day due to: {reason}."
            )


def delay_info_hours(info: Dict[str, Any]) -> float:
    return float(info.get("remaining_hours_needed", 0.0))
