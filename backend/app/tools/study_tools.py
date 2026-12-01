from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models import QuizResult, StudyMaterial
from app.tools.context import ToolContext
from app.utils.serializers import safe_json_dumps, safe_json_loads


class StudyTopicArgs(BaseModel):
    topic: str = Field(..., min_length=2)
    goal_id: Optional[str] = None
    task_id: Optional[str] = None
    focus_weak_area: bool = False


class GenerateQuizArgs(BaseModel):
    topic: str = Field(..., min_length=2)
    goal_id: Optional[str] = None
    task_id: Optional[str] = None
    num_questions: int = Field(default=5, ge=2, le=15)
    difficulty: str = "intermediate"


class EvaluateQuizArgs(BaseModel):
    quiz_id: str
    answers: Dict[str, str]


def generate_study_notes(ctx: ToolContext, args: StudyTopicArgs) -> Dict[str, Any]:
    emphasis = "Pay extra attention to common pitfalls, step-by-step examples, and foundational clarity because the student flagged this as a weak area." if args.focus_weak_area else ""
    markdown = ctx.gemini.generate_text(
        system_instruction=(
            "You are DeadlinePilot AI's Academic Study Assistant. Produce structured, concise, high-retention "
            "study notes in GitHub-flavored Markdown with key concepts, clear code/worked examples, common mistakes, "
            "and a quick summary checklist."
        ),
        prompt=f"Create comprehensive exam-focused study notes for the topic: '{args.topic}'. {emphasis}",
    )
    record = StudyMaterial(
        goal_id=args.goal_id or ctx.goal_id,
        task_id=args.task_id or ctx.task_id,
        topic=args.topic,
        material_type="NOTES",
        content_markdown=markdown,
        metadata_json=safe_json_dumps({"focus_weak_area": args.focus_weak_area}),
    )
    ctx.db.add(record)
    ctx.db.commit()
    ctx.db.refresh(record)
    return {
        "material_id": record.id,
        "topic": record.topic,
        "material_type": record.material_type,
        "content_markdown": record.content_markdown,
        "created_at": record.created_at.isoformat(),
    }


def explain_topic(ctx: ToolContext, args: StudyTopicArgs) -> Dict[str, Any]:
    emphasis = "Break it down from first principles using simple analogies before advancing." if args.focus_weak_area else ""
    markdown = ctx.gemini.generate_text(
        system_instruction=(
            "You are an expert tutor. Explain concepts intuitively with concrete examples, step-by-step intuition, "
            "and a 3-point takeaway."
        ),
        prompt=f"Explain '{args.topic}' clearly for a student preparing for an exam. {emphasis}",
    )
    record = StudyMaterial(
        goal_id=args.goal_id or ctx.goal_id,
        task_id=args.task_id or ctx.task_id,
        topic=args.topic,
        material_type="EXPLANATION",
        content_markdown=markdown,
        metadata_json=safe_json_dumps({"focus_weak_area": args.focus_weak_area}),
    )
    ctx.db.add(record)
    ctx.db.commit()
    ctx.db.refresh(record)
    return {
        "material_id": record.id,
        "topic": record.topic,
        "material_type": record.material_type,
        "content_markdown": record.content_markdown,
        "created_at": record.created_at.isoformat(),
    }


def generate_practice_questions(ctx: ToolContext, args: StudyTopicArgs) -> Dict[str, Any]:
    markdown = ctx.gemini.generate_text(
        system_instruction=(
            "You are an academic exam coach. Generate 5 graduated practice problems (2 foundational, 2 intermediate, "
            "1 exam-challenge) with hints and collapsible/clear solution walkthroughs."
        ),
        prompt=f"Generate exam practice questions with detailed solutions for topic: '{args.topic}'.",
    )
    record = StudyMaterial(
        goal_id=args.goal_id or ctx.goal_id,
        task_id=args.task_id or ctx.task_id,
        topic=args.topic,
        material_type="PRACTICE_QUESTIONS",
        content_markdown=markdown,
        metadata_json=safe_json_dumps({"focus_weak_area": args.focus_weak_area}),
    )
    ctx.db.add(record)
    ctx.db.commit()
    ctx.db.refresh(record)
    return {
        "material_id": record.id,
        "topic": record.topic,
        "material_type": record.material_type,
        "content_markdown": record.content_markdown,
        "created_at": record.created_at.isoformat(),
    }


def generate_quiz(ctx: ToolContext, args: GenerateQuizArgs) -> Dict[str, Any]:
    payload = ctx.gemini.generate_json(
        system_instruction=(
            "Generate a structured multiple-choice quiz as JSON with key 'questions', where each item has: "
            "'id' (e.g. 'q1'), 'question' (string), 'options' (array of 4 strings labeled A/B/C/D or plain choices), "
            "'correct_answer' (exact string matching the right option or option letter), and 'explanation' (string)."
        ),
        prompt=(
            f"Create a {args.difficulty} quiz with {args.num_questions} questions on '{args.topic}'."
        ),
    )
    questions: List[Dict[str, Any]] = payload.get("questions", [])
    quiz = QuizResult(
        goal_id=args.goal_id or ctx.goal_id,
        task_id=args.task_id or ctx.task_id,
        topic=args.topic,
        questions_json=safe_json_dumps(questions),
        max_score=float(len(questions)),
        status="GENERATED",
    )
    ctx.db.add(quiz)
    ctx.db.commit()
    ctx.db.refresh(quiz)

    # Return public questions (including options) cleanly
    return {
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "num_questions": len(questions),
        "questions": questions,
        "status": quiz.status,
    }


def evaluate_quiz_answers(ctx: ToolContext, args: EvaluateQuizArgs) -> Dict[str, Any]:
    quiz = ctx.db.query(QuizResult).filter(QuizResult.id == args.quiz_id).first()
    if not quiz:
        return {"evaluated": False, "error": f"Quiz '{args.quiz_id}' not found."}

    questions = safe_json_loads(quiz.questions_json, [])
    feedback = []
    correct_count = 0

    for q in questions:
        qid = str(q.get("id", ""))
        expected = str(q.get("correct_answer", "")).strip()
        given = str(args.answers.get(qid, "")).strip()
        is_correct = False
        if given and expected:
            if given.lower() == expected.lower():
                is_correct = True
            elif len(given) >= 1 and len(expected) >= 1 and given[0].upper() == expected[0].upper() and (
                len(given) == 1 or len(expected) == 1 or expected.startswith(f"{given[0].upper()})") or expected.startswith(f"{given[0].upper()}.")
            ):
                is_correct = True
        if is_correct:
            correct_count += 1
        feedback.append(
            {
                "question_id": qid,
                "question": q.get("question", ""),
                "given_answer": given,
                "correct_answer": expected,
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
            }
        )

    total = len(questions) or 1
    percentage = round((correct_count / total) * 100.0, 1)
    evaluation = {
        "score": correct_count,
        "max_score": len(questions),
        "percentage": percentage,
        "feedback": feedback,
        "recommendation": (
            "Strong mastery! Ready to move to the next topic."
            if percentage >= 75
            else "Review the missed concepts and practice more questions on this topic."
        ),
    }

    quiz.user_answers_json = safe_json_dumps(args.answers)
    quiz.evaluation_json = safe_json_dumps(evaluation)
    quiz.score = float(correct_count)
    quiz.max_score = float(len(questions))
    quiz.status = "EVALUATED"
    quiz.evaluated_at = datetime.now(timezone.utc)
    ctx.db.commit()
    ctx.db.refresh(quiz)

    return {
        "evaluated": True,
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        **evaluation,
    }
