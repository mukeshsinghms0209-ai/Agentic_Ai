from dataclasses import dataclass
import hashlib
import time
from typing import Any, Callable, Dict, List, Optional, Type
from pydantic import BaseModel, ValidationError

from app.models import ToolExecution
from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiAPIError
from app.tools import (
    goal_tools,
    monitoring_tools,
    replanning_tools,
    scheduling_tools,
    study_tools,
    task_tools,
)
from app.tools.context import ToolContext
from app.utils.serializers import safe_json_dumps, safe_json_loads


@dataclass
class RegisteredTool:
    name: str
    category: str
    description: str
    args_model: Type[BaseModel]
    handler: Callable[[ToolContext, Any], Dict[str, Any]]


def _resolve_json_type(prop: Dict[str, Any], defs: Dict[str, Any]) -> Dict[str, Any]:
    if "$ref" in prop:
        ref_name = prop["$ref"].split("/")[-1]
        prop = defs.get(ref_name, {})

    if "anyOf" in prop:
        non_null = [item for item in prop["anyOf"] if item.get("type") != "null"]
        prop = non_null[0] if non_null else {"type": "string"}

    ptype = prop.get("type", "string")
    type_map = {
        "string": "STRING",
        "integer": "INTEGER",
        "number": "NUMBER",
        "boolean": "BOOLEAN",
        "array": "ARRAY",
        "object": "OBJECT",
    }
    schema: Dict[str, Any] = {
        "type": type_map.get(ptype, "STRING"),
    }
    if "description" in prop:
        schema["description"] = prop["description"]
    if "enum" in prop:
        schema["enum"] = prop["enum"]
    if ptype == "array":
        items = prop.get("items", {"type": "string"})
        schema["items"] = _resolve_json_type(items, defs)
    elif ptype == "object":
        sub_props = prop.get("properties", {})
        if sub_props:
            schema["properties"] = {
                k: _resolve_json_type(v, defs) for k, v in sub_props.items()
            }
    return schema


def pydantic_to_gemini_parameters(model_cls: Type[BaseModel]) -> Dict[str, Any]:
    raw = model_cls.model_json_schema()
    defs = raw.get("$defs", {})
    props = raw.get("properties", {})
    converted_props = {
        k: _resolve_json_type(v, defs) for k, v in props.items()
    }
    result: Dict[str, Any] = {
        "type": "OBJECT",
        "properties": converted_props,
    }
    required = raw.get("required", [])
    if required:
        result["required"] = required
    return result


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: Dict[str, RegisteredTool] = {}
        self._register_defaults()

    def register(self, tool: RegisteredTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[RegisteredTool]:
        return self._tools.get(name)

    def list_tools(self) -> List[Dict[str, str]]:
        return [
            {"name": t.name, "category": t.category, "description": t.description}
            for t in self._tools.values()
        ]

    def get_gemini_declarations(self, allowed_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        decls = []
        for tool in self._tools.values():
            if allowed_names is not None and tool.name not in allowed_names:
                continue
            decls.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": pydantic_to_gemini_parameters(tool.args_model),
                }
            )
        return decls

    def execute_tool(
        self,
        ctx: ToolContext,
        tool_name: str,
        raw_args: Dict[str, Any],
        *,
        stage: str = "ACT",
        allow_duplicate: bool = True,
    ) -> Dict[str, Any]:
        tool = self.get(tool_name)
        if not tool:
            return {
                "success": False,
                "verified": False,
                "error": f"Unknown tool '{tool_name}'.",
            }

        # Validate arguments via Pydantic
        try:
            validated_args = tool.args_model(**(raw_args or {}))
        except ValidationError as exc:
            err = f"Invalid arguments for '{tool_name}': {exc.errors()}"
            log_activity(
                ctx.db,
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                stage=stage,
                event_type="TOOL_VALIDATION_FAILED",
                title=f"Validation failed for {tool_name}",
                detail=err,
                tool_name=tool_name,
                input_data=raw_args,
                success=False,
            )
            ctx.db.commit()
            return {"success": False, "verified": False, "error": err}

        # Duplicate-action protection via idempotency key when requested
        key_payload = safe_json_dumps({"tool": tool_name, "goal_id": ctx.goal_id, "task_id": ctx.task_id, "args": raw_args})
        idempotency_key = hashlib.sha256(key_payload.encode("utf-8")).hexdigest()[:32]
        if not allow_duplicate and ctx.task_id:
            existing = (
                ctx.db.query(ToolExecution)
                .filter(
                    ToolExecution.task_id == ctx.task_id,
                    ToolExecution.tool_name == tool_name,
                    ToolExecution.idempotency_key == idempotency_key,
                    ToolExecution.success == True,  # noqa: E712
                    ToolExecution.verified == True,  # noqa: E712
                )
                .first()
            )
            if existing:
                return {
                    "success": True,
                    "verified": True,
                    "deduplicated": True,
                    "execution_id": existing.id,
                    "output": safe_json_loads(existing.result_json, {}),
                    "verification_note": "Skipped duplicate execution; verified result already persisted.",
                }

        start_ts = time.perf_counter()
        try:
            output = tool.handler(ctx, validated_args)
            duration_ms = int((time.perf_counter() - start_ts) * 1000)

            # Verify output is structured and free of tool-level error
            verified, verification_note = self._verify_tool_output(tool_name, output)
            success = verified and ("error" not in output)

            exec_row = ToolExecution(
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                tool_name=tool_name,
                arguments_json=safe_json_dumps(validated_args.model_dump()),
                result_json=safe_json_dumps(output),
                verified=verified,
                verification_note=verification_note,
                success=success,
                error_message=output.get("error") if isinstance(output, dict) else None,
                duration_ms=duration_ms,
                idempotency_key=idempotency_key,
            )
            ctx.db.add(exec_row)
            log_activity(
                ctx.db,
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                stage=stage,
                event_type="TOOL_EXECUTED" if success else "TOOL_FAILED",
                title=f"Executed {tool_name}",
                detail=verification_note,
                tool_name=tool_name,
                input_data=validated_args.model_dump(),
                output_data=output,
                duration_ms=duration_ms,
                success=success,
            )
            ctx.db.commit()
            return {
                "success": success,
                "verified": verified,
                "execution_id": exec_row.id,
                "duration_ms": duration_ms,
                "verification_note": verification_note,
                "output": output,
            }
        except GeminiAPIError as exc:
            duration_ms = int((time.perf_counter() - start_ts) * 1000)
            exec_row = ToolExecution(
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                tool_name=tool_name,
                arguments_json=safe_json_dumps(validated_args.model_dump()),
                result_json="{}",
                verified=False,
                verification_note="Gemini API failure",
                success=False,
                error_message=exc.message,
                duration_ms=duration_ms,
                idempotency_key=idempotency_key,
            )
            ctx.db.add(exec_row)
            log_activity(
                ctx.db,
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                stage=stage,
                event_type="TOOL_FAILED",
                title=f"{tool_name} failed",
                detail=exc.message,
                tool_name=tool_name,
                input_data=validated_args.model_dump(),
                output_data={"error": exc.message},
                duration_ms=duration_ms,
                success=False,
            )
            ctx.db.commit()
            return {
                "success": False,
                "verified": False,
                "execution_id": exec_row.id,
                "duration_ms": duration_ms,
                "error": exc.message,
            }
        except Exception as exc:
            duration_ms = int((time.perf_counter() - start_ts) * 1000)
            exec_row = ToolExecution(
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                tool_name=tool_name,
                arguments_json=safe_json_dumps(validated_args.model_dump()),
                result_json="{}",
                verified=False,
                verification_note="Unhandled tool exception",
                success=False,
                error_message=str(exc),
                duration_ms=duration_ms,
                idempotency_key=idempotency_key,
            )
            ctx.db.add(exec_row)
            log_activity(
                ctx.db,
                run_id=ctx.run_id,
                goal_id=ctx.goal_id,
                task_id=ctx.task_id,
                stage=stage,
                event_type="TOOL_FAILED",
                title=f"{tool_name} crashed",
                detail=str(exc),
                tool_name=tool_name,
                input_data=validated_args.model_dump(),
                output_data={"error": str(exc)},
                duration_ms=duration_ms,
                success=False,
            )
            ctx.db.commit()
            return {
                "success": False,
                "verified": False,
                "execution_id": exec_row.id,
                "duration_ms": duration_ms,
                "error": str(exc),
            }

    @staticmethod
    def _verify_tool_output(tool_name: str, output: Any) -> tuple[bool, str]:
        if not isinstance(output, dict):
            return False, f"{tool_name} returned non-dictionary output."
        if "error" in output:
            return False, f"{tool_name} reported error: {output['error']}"
        if tool_name in ("generate_study_notes", "explain_topic", "generate_practice_questions"):
            ok = bool(output.get("material_id") and output.get("content_markdown"))
            return ok, "Verified persisted study material in database." if ok else "Study material missing content or DB ID."
        if tool_name == "generate_quiz":
            ok = bool(output.get("quiz_id") and len(output.get("questions", [])) > 0)
            return ok, "Verified generated quiz persisted in database." if ok else "Quiz returned zero questions."
        if tool_name == "generate_daily_schedule":
            ok = len(output.get("schedule", [])) > 0
            return ok, f"Verified {len(output.get('schedule', []))} daily schedule blocks saved." if ok else "No schedule blocks created."
        return True, f"Verified structured output from {tool_name}."

    def _register_defaults(self) -> None:
        defs = [
            # TOOL 1: Goal Management
            RegisteredTool("create_goal", "goal", "Create and persist a new student academic goal.", goal_tools.CreateGoalArgs, goal_tools.create_goal),
            RegisteredTool("get_goal", "goal", "Retrieve a goal by its goal_id.", goal_tools.GetGoalArgs, goal_tools.get_goal),
            RegisteredTool("update_goal", "goal", "Update properties or status of an existing goal.", goal_tools.UpdateGoalArgs, goal_tools.update_goal),
            RegisteredTool("list_goals", "goal", "List all goals optionally filtered by status.", goal_tools.ListGoalsArgs, goal_tools.list_goals),
            # TOOL 2: Task Management
            RegisteredTool("create_task", "task", "Create a new study or execution task under a goal.", task_tools.CreateTaskArgs, task_tools.create_task),
            RegisteredTool("get_tasks", "task", "Fetch tasks optionally filtered by goal_id and status.", task_tools.GetTasksArgs, task_tools.get_tasks),
            RegisteredTool("update_task", "task", "Update fields on a task such as priority, duration, or student completion.", task_tools.UpdateTaskArgs, task_tools.update_task),
            RegisteredTool("update_task_status", "task", "Update execution status (PENDING/RUNNING/DONE/FAILED/BLOCKED) of a task.", task_tools.UpdateTaskStatusArgs, task_tools.update_task_status),
            RegisteredTool("get_task_history", "task", "Retrieve execution activities and tool history for a task.", task_tools.GetTaskHistoryArgs, task_tools.get_task_history),
            # TOOL 3: Smart Scheduling
            RegisteredTool("calculate_available_days", "scheduling", "Calculate available days remaining until goal deadline.", scheduling_tools.CalculateAvailableDaysArgs, scheduling_tools.calculate_available_days),
            RegisteredTool("calculate_remaining_hours", "scheduling", "Compare remaining study hours needed against available time budget.", scheduling_tools.GoalIdArgs, scheduling_tools.calculate_remaining_hours),
            RegisteredTool("estimate_task_duration", "scheduling", "Estimate realistic study duration in minutes for a topic.", scheduling_tools.EstimateTaskDurationArgs, scheduling_tools.estimate_task_duration),
            RegisteredTool("generate_daily_schedule", "scheduling", "Generate dependency-aware daily schedule blocks across available days.", scheduling_tools.GenerateDailyScheduleArgs, scheduling_tools.generate_daily_schedule),
            RegisteredTool("detect_schedule_conflicts", "scheduling", "Detect overallocated days or tasks scheduled past deadline.", scheduling_tools.GoalIdArgs, scheduling_tools.detect_schedule_conflicts),
            RegisteredTool("validate_deadline", "scheduling", "Validate whether a goal deadline is feasible with current workload.", scheduling_tools.GoalIdArgs, scheduling_tools.validate_deadline),
            # TOOL 4: Study Assistant
            RegisteredTool("generate_study_notes", "study", "Generate structured exam study notes for a topic and save to database.", study_tools.StudyTopicArgs, study_tools.generate_study_notes),
            RegisteredTool("explain_topic", "study", "Generate an intuitive first-principles explanation for a topic.", study_tools.StudyTopicArgs, study_tools.explain_topic),
            RegisteredTool("generate_practice_questions", "study", "Generate graduated practice problems with worked solutions for a topic.", study_tools.StudyTopicArgs, study_tools.generate_practice_questions),
            RegisteredTool("generate_quiz", "study", "Generate an interactive multiple-choice quiz for a topic and persist it.", study_tools.GenerateQuizArgs, study_tools.generate_quiz),
            RegisteredTool("evaluate_quiz_answers", "study", "Evaluate student answers for a saved quiz and compute score and feedback.", study_tools.EvaluateQuizArgs, study_tools.evaluate_quiz_answers),
            # TOOL 5: Progress Monitoring
            RegisteredTool("calculate_completion_percentage", "monitoring", "Calculate AI completion and student mastery completion percentages.", monitoring_tools.OptionalGoalArgs, monitoring_tools.calculate_completion_percentage),
            RegisteredTool("get_pending_tasks", "monitoring", "List pending or blocked tasks ordered by priority.", monitoring_tools.OptionalGoalArgs, monitoring_tools.get_pending_tasks),
            RegisteredTool("get_overdue_tasks", "monitoring", "List tasks whose due date has passed without completion.", monitoring_tools.OptionalGoalArgs, monitoring_tools.get_overdue_tasks),
            RegisteredTool("analyze_progress", "monitoring", "Analyze overall task progress, status breakdown, and delay risk level.", monitoring_tools.OptionalGoalArgs, monitoring_tools.analyze_progress),
            RegisteredTool("generate_progress_report", "monitoring", "Generate a structured progress report with recommended next actions.", monitoring_tools.OptionalGoalArgs, monitoring_tools.generate_progress_report),
            # TOOL 6: Autonomous Replanning
            RegisteredTool("detect_delays", "replanning", "Detect missed sessions, overdue tasks, or capacity deficits for a goal.", replanning_tools.DetectDelaysArgs, replanning_tools.detect_delays),
            RegisteredTool("analyze_failed_tasks", "replanning", "Inspect failed tasks for a goal to prepare recovery.", replanning_tools.GoalOnlyArgs, replanning_tools.analyze_failed_tasks),
            RegisteredTool("preserve_completed_tasks", "replanning", "Mark completed tasks as preserved so replanning never deletes finished work.", replanning_tools.GoalOnlyArgs, replanning_tools.preserve_completed_tasks),
            RegisteredTool("generate_revised_schedule", "replanning", "Create a new versioned schedule for remaining tasks while preserving completed tasks.", replanning_tools.GenerateRevisedScheduleArgs, replanning_tools.generate_revised_schedule),
            RegisteredTool("save_replanning_history", "replanning", "Persist an auditable OLD vs NEW schedule replanning record.", replanning_tools.SaveReplanningHistoryArgs, replanning_tools.save_replanning_history),
        ]
        for item in defs:
            self.register(item)


tool_registry = ToolRegistry()
