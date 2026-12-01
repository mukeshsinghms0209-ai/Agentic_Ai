from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AgentRun, Goal, Task
from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiAPIError, GeminiClientService
from app.tools.context import ToolContext
from app.tools.registry import tool_registry
from app.utils.serializers import safe_json_loads, serialize_goal, serialize_task


STUDY_TOOLS = [
    "generate_study_notes",
    "explain_topic",
    "generate_practice_questions",
    "generate_quiz",
]


class ExecutionEngineAgent:
    """Stages 5, 6, 7 & 9: Autonomous Execution Engine with Gemini function calling, verification, retries, and controls."""

    def execute_goal(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        goal_id: str,
        max_steps: Optional[int] = None,
        target_task_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        settings = get_settings()
        limit = max_steps or settings.max_execution_steps

        goal = db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            return {"error": f"Goal '{goal_id}' not found.", "status_code": 404}

        if goal.status == "PENDING_APPROVAL":
            return {
                "error": "Plan has not been approved yet. Human approval is required before autonomous execution.",
                "status_code": 409,
            }

        run = AgentRun(
            goal_id=goal.id,
            run_type="EXECUTE",
            current_stage="ACT",
            status="RUNNING",
            max_steps=limit,
        )
        db.add(run)
        goal.status = "IN_PROGRESS"
        db.commit()
        db.refresh(run)

        executed_results: List[Dict[str, Any]] = []
        weak_areas = {w.lower() for w in safe_json_loads(goal.weak_areas_json, [])}
        declarations = tool_registry.get_gemini_declarations(allowed_names=STUDY_TOOLS)

        steps_taken = 0
        while steps_taken < limit:
            db.refresh(run)
            if run.status in ("PAUSED", "STOPPED"):
                break

            task = self._select_next_eligible_task(db, goal.id, target_task_id=target_task_id)
            if not task:
                break

            steps_taken += 1
            run.steps_executed = steps_taken
            run.current_stage = "ACT"

            # Student-only tasks cannot be falsely marked completed by AI
            if task.execution_type == "STUDENT_TASK":
                task.status = "BLOCKED"
                task.last_error = "Waiting for student to complete self-study session and confirm mastery."
                log_activity(
                    db,
                    run_id=run.id,
                    goal_id=goal.id,
                    task_id=task.id,
                    stage="OBSERVE",
                    event_type="STUDENT_ACTION_REQUIRED",
                    title=f"Student participation required: {task.title}",
                    detail="AI paused on student-only task; student confirmation required.",
                    success=True,
                )
                db.commit()
                executed_results.append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "status": task.status,
                        "note": "Awaiting student completion.",
                    }
                )
                if target_task_id:
                    break
                continue

            task.status = "RUNNING"
            db.commit()

            # Stage 5: Ask Gemini to select the tool and arguments via real function calling
            is_weak = task.topic.lower() in weak_areas
            tool_choice = self._select_tool_with_gemini(
                db=db,
                gemini=gemini,
                run_id=run.id,
                goal=goal,
                task=task,
                is_weak=is_weak,
                declarations=declarations,
            )

            if "error" in tool_choice:
                task.retry_count += 1
                task.status = "FAILED"
                task.last_error = tool_choice["error"]
                db.commit()
                executed_results.append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "status": "FAILED",
                        "error": tool_choice["error"],
                    }
                )
                if target_task_id or task.retry_count >= task.max_retries:
                    break
                continue

            chosen_tool = tool_choice["tool_name"]
            chosen_args = tool_choice["arguments"]
            # Enforce grounded IDs so Gemini tool calls always persist under the exact goal/task
            chosen_args["goal_id"] = goal.id
            chosen_args["task_id"] = task.id
            chosen_args.setdefault("topic", task.topic)
            if chosen_tool in ("generate_study_notes", "explain_topic", "generate_practice_questions"):
                chosen_args.setdefault("focus_weak_area", is_weak)

            # Stage 5 & 6: Execute tool with duplicate-action protection & capture actual output
            ctx = ToolContext(
                db=db,
                gemini=gemini,
                user_id=goal.user_id,
                run_id=run.id,
                goal_id=goal.id,
                task_id=task.id,
            )
            exec_res = tool_registry.execute_tool(
                ctx,
                chosen_tool,
                chosen_args,
                stage="ACT",
                allow_duplicate=False,
            )

            # Stage 7: Verification
            run.current_stage = "VERIFY"
            if exec_res.get("success") and exec_res.get("verified"):
                task.status = "DONE"
                task.ai_action_completed = True
                task.assigned_tool = chosen_tool
                task.last_error = None
                log_activity(
                    db,
                    run_id=run.id,
                    goal_id=goal.id,
                    task_id=task.id,
                    stage="VERIFY",
                    event_type="RESULT_VERIFIED",
                    title=f"Verified output for '{task.title}'",
                    detail=exec_res.get("verification_note", "Database record verified."),
                    tool_name=chosen_tool,
                    output_data={"verified": True, "execution_id": exec_res.get("execution_id")},
                    duration_ms=exec_res.get("duration_ms", 0),
                    success=True,
                )
                db.commit()
                executed_results.append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "tool_name": chosen_tool,
                        "status": task.status,
                        "verified": True,
                        "output": exec_res.get("output"),
                    }
                )
            else:
                task.retry_count += 1
                task.status = "FAILED"
                task.last_error = exec_res.get("error") or exec_res.get("verification_note") or "Verification failed."
                log_activity(
                    db,
                    run_id=run.id,
                    goal_id=goal.id,
                    task_id=task.id,
                    stage="VERIFY",
                    event_type="VERIFICATION_FAILED",
                    title=f"Verification failed for '{task.title}'",
                    detail=task.last_error,
                    tool_name=chosen_tool,
                    success=False,
                )
                db.commit()
                executed_results.append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "tool_name": chosen_tool,
                        "status": "FAILED",
                        "verified": False,
                        "error": task.last_error,
                    }
                )

            if target_task_id:
                break

        # Stage 9: Completion summary
        all_tasks = db.query(Task).filter(Task.goal_id == goal.id).order_by(Task.order_index.asc()).all()
        done_tasks = [t for t in all_tasks if t.status == "DONE"]
        pending_tasks = [t for t in all_tasks if t.status in ("PENDING", "BLOCKED")]
        failed_tasks = [t for t in all_tasks if t.status == "FAILED"]

        if run.status == "RUNNING":
            run.status = "COMPLETED"
            run.current_stage = "COMPLETE"
            run.ended_at = datetime.now(timezone.utc)

        if all(t.status == "DONE" and t.student_completed for t in all_tasks) and all_tasks:
            goal.status = "COMPLETED"
        elif run.status == "PAUSED":
            goal.status = "PAUSED"
        elif run.status == "STOPPED":
            goal.status = "STOPPED"

        summary = (
            f"Executed {steps_taken} step(s). AI tasks done: {len(done_tasks)}/{len(all_tasks)}. "
            f"Remaining/blocked: {len(pending_tasks)}. Failed: {len(failed_tasks)}."
        )
        run.summary = summary
        log_activity(
            db,
            run_id=run.id,
            goal_id=goal.id,
            stage="COMPLETE",
            event_type="EXECUTION_SUMMARY",
            title="Autonomous execution cycle completed",
            detail=summary,
            output_data={
                "completed_count": len(done_tasks),
                "remaining_count": len(pending_tasks),
                "failed_count": len(failed_tasks),
                "next_for_student": [t.title for t in all_tasks if t.status == "DONE" and not t.student_completed][:3],
            },
            success=len(failed_tasks) == 0,
        )
        db.commit()
        db.refresh(goal)

        return {
            "run_id": run.id,
            "run_status": run.status,
            "goal": serialize_goal(goal),
            "steps_executed": steps_taken,
            "executed": executed_results,
            "summary": summary,
            "tasks": [serialize_task(t) for t in all_tasks],
        }

    def _select_next_eligible_task(
        self,
        db: Session,
        goal_id: str,
        target_task_id: Optional[str] = None,
    ) -> Optional[Task]:
        tasks = db.query(Task).filter(Task.goal_id == goal_id).order_by(Task.order_index.asc(), Task.priority_score.desc()).all()
        by_id = {t.id: t for t in tasks}

        if target_task_id:
            t = by_id.get(target_task_id)
            if not t:
                return None
            if t.status == "FAILED" and t.retry_count < t.max_retries:
                return t
            if t.status == "PENDING":
                return t
            return None

        for t in tasks:
            if t.status not in ("PENDING", "FAILED"):
                continue
            if t.status == "FAILED" and t.retry_count >= t.max_retries:
                continue
            deps = [by_id.get(d.depends_on_task_id) for d in (t.dependencies or [])]
            if any(dep is not None and dep.status != "DONE" for dep in deps):
                continue
            return t
        return None

    def _select_tool_with_gemini(
        self,
        *,
        db: Session,
        gemini: GeminiClientService,
        run_id: str,
        goal: Goal,
        task: Task,
        is_weak: bool,
        declarations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        system_instruction = (
            "You are DeadlinePilot AI's Autonomous Execution Agent. Select the single best study tool to execute "
            "the given task by calling one of the declared functions. Always choose a function call."
        )
        prompt = (
            f"Goal: {goal.title} ({goal.subject})\n"
            f"Task ID: {task.id}\n"
            f"Task Title: {task.title}\n"
            f"Task Description: {task.description}\n"
            f"Topic: {task.topic}\n"
            f"Is Weak Area: {is_weak}\n"
            f"Suggested Tool: {task.assigned_tool or 'choose best fit'}\n"
            "Call the most appropriate function now with goal_id, task_id, and topic."
        )
        try:
            res = gemini.select_tool_call(
                system_instruction=system_instruction,
                prompt=prompt,
                function_declarations=declarations,
            )
            calls = res.get("function_calls") or []
            if not calls:
                # If Gemini replied without invoking a tool, check if task had an explicit assigned_tool or return error
                err_msg = f"Gemini did not return a function call for task '{task.title}'."
                log_activity(
                    db,
                    run_id=run_id,
                    goal_id=goal.id,
                    task_id=task.id,
                    stage="ACT",
                    event_type="TOOL_SELECTION_FAILED",
                    title="Gemini returned no tool call",
                    detail=err_msg,
                    success=False,
                )
                db.commit()
                return {"error": err_msg}

            selected = calls[0]
            log_activity(
                db,
                run_id=run_id,
                goal_id=goal.id,
                task_id=task.id,
                stage="ACT",
                event_type="TOOL_SELECTED",
                title=f"Gemini selected {selected['name']}",
                detail=f"Selected tool '{selected['name']}' for topic '{task.topic}'.",
                tool_name=selected["name"],
                input_data=selected["args"],
                success=True,
            )
            db.commit()
            return {"tool_name": selected["name"], "arguments": selected["args"]}
        except GeminiAPIError as exc:
            log_activity(
                db,
                run_id=run_id,
                goal_id=goal.id,
                task_id=task.id,
                stage="ACT",
                event_type="GEMINI_ERROR",
                title="Gemini tool selection failed",
                detail=exc.message,
                success=False,
            )
            db.commit()
            return {"error": exc.message}
