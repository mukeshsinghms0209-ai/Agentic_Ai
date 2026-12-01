from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.services.activity_logger import log_activity
from app.services.gemini_client import GeminiClientService


class GoalUnderstandingAgent:
    """Stage 1 (Perception): Extracts structured goal, deadline, constraints, weak areas, and clarifications."""

    def analyze_instruction(
        self,
        db: Session,
        gemini: GeminiClientService,
        *,
        instruction: str,
        memories: List[Dict[str, Any]],
        override_hours: Optional[float] = None,
        override_deadline_days: Optional[int] = None,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        log_activity(
            db,
            run_id=run_id,
            stage="PERCEIVE",
            event_type="GOAL_RECEIVED",
            title="Goal instruction received",
            detail=instruction,
            input_data={"instruction": instruction},
            success=True,
        )
        db.commit()

        today = date.today()
        memory_summary = "\n".join(f"- [{m['memory_type']}] {m['value']}" for m in memories[:8]) or "None recorded yet."
        system_instruction = (
            "You are DeadlinePilot AI's Goal Understanding Module. Parse the student's natural-language goal "
            "and return STRICT JSON with these keys:\n"
            "- title (string, concise goal title)\n"
            "- subject (string, main academic subject)\n"
            "- topics (array of strings, specific syllabus topics to cover)\n"
            "- weak_areas (array of strings, topics where the student struggles)\n"
            "- constraints (array of strings, schedule or personal constraints)\n"
            "- deadline_days (integer >= 1, number of days from today until deadline; default 5 if unspecified)\n"
            "- available_hours_per_day (number > 0, daily study hours; default 3.0 if unspecified)\n"
            "- priorities (object mapping topic -> CRITICAL/HIGH/MEDIUM/LOW)\n"
            "- clarification_needed (boolean; true ONLY if critical info like subject/goal is completely missing)\n"
            "- clarification_questions (array of strings; concise questions if clarification_needed is true)\n"
            "- concise_reasoning (string; 2-3 sentences explaining the perception and prioritization strategy without private CoT)"
        )
        prompt = (
            f"Today's date: {today.isoformat()}\n"
            f"Known student memory:\n{memory_summary}\n\n"
            f"Student instruction:\n\"\"\"{instruction}\"\"\"\n"
        )

        parsed = gemini.generate_json(system_instruction=system_instruction, prompt=prompt, temperature=0.15)

        deadline_days = override_deadline_days or int(parsed.get("deadline_days") or 5)
        deadline_days = max(1, min(deadline_days, 365))
        daily_hours = float(override_hours or parsed.get("available_hours_per_day") or 3.0)
        daily_hours = max(0.5, min(daily_hours, 16.0))

        result = {
            "title": str(parsed.get("title") or "Academic Study Plan").strip(),
            "subject": str(parsed.get("subject") or "General").strip(),
            "topics": [str(t).strip() for t in (parsed.get("topics") or []) if str(t).strip()],
            "weak_areas": [str(w).strip() for w in (parsed.get("weak_areas") or []) if str(w).strip()],
            "constraints": [str(c).strip() for c in (parsed.get("constraints") or []) if str(c).strip()],
            "deadline_days": deadline_days,
            "deadline": (today + timedelta(days=deadline_days - 1)).isoformat(),
            "available_hours_per_day": daily_hours,
            "priorities": parsed.get("priorities") or {},
            "clarification_needed": bool(parsed.get("clarification_needed", False)),
            "clarification_questions": [str(q) for q in (parsed.get("clarification_questions") or [])],
            "concise_reasoning": str(parsed.get("concise_reasoning") or "Structured topics and allocated extra time for weak areas."),
        }

        log_activity(
            db,
            run_id=run_id,
            stage="REASON",
            event_type="GEMINI_ANALYSIS",
            title="Gemini parsed goal and constraints",
            detail=result["concise_reasoning"],
            output_data=result,
            success=True,
        )
        db.commit()
        return result
