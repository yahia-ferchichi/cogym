import json

import litellm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import ComputedMetric, Workout
from app.schemas.workout import ChatResponse, SuggestionResponse, WorkoutCreate

PARSE_SYSTEM_PROMPT = """\
You are a workout parser. Convert the user's natural language workout description \
into structured JSON. Return ONLY valid JSON matching this schema:

{
  "date": "YYYY-MM-DD",
  "exercises": [
    {
      "name": "exercise name (lowercase)",
      "sets": <int>,
      "reps": <int>,
      "weight": <float in kg>,
      "rpe": <float 1-10 or null>
    }
  ]
}

Rules:
- If no date is mentioned, use today's date.
- Normalize exercise names to lowercase (e.g. "Bench Press" → "bench press").
- If weight is in lbs, convert to kg (divide by 2.205).
- If no weight is mentioned (bodyweight exercises), set weight to 0.0.
- If RPE is not mentioned, set it to null.
- For cardio/sprint exercises, set sets=1, reps=1, weight=0.0.
- Return ONLY the JSON object, no markdown, no explanation.
"""

SUGGEST_SYSTEM_PROMPT = """\
You are a workout coach. Based on the user's recent training metrics, suggest the \
next workout session. Return ONLY valid JSON matching this schema:

{
  "exercises": [
    {
      "name": "exercise name",
      "sets": <int>,
      "reps": <int>,
      "weight": <float in kg>,
      "reasoning": "brief explanation"
    }
  ],
  "overall_reasoning": "overall session reasoning"
}

Guidelines:
- Apply progressive overload where appropriate.
- Consider fatigue scores — if high, suggest deload or lighter work.
- Vary rep ranges for balanced development.
- Return ONLY the JSON object, no markdown, no explanation.
"""


def _call_llm(system_prompt: str, user_message: str, temperature: float) -> str:
    kwargs: dict = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": temperature,
    }
    if settings.llm_api_base:
        kwargs["api_base"] = settings.llm_api_base
    if settings.llm_api_key:
        kwargs["api_key"] = settings.llm_api_key

    response = litellm.completion(**kwargs)
    return response.choices[0].message.content.strip()


def _extract_json(text: str) -> str:
    """Strip markdown code fences if present."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Drop first and last lines (fences)
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_workout(raw_text: str) -> WorkoutCreate:
    from datetime import date as date_type

    user_msg = f"Today's date is {date_type.today().isoformat()}.\n\n{raw_text}"
    raw_response = _call_llm(PARSE_SYSTEM_PROMPT, user_msg, temperature=0.1)
    cleaned = _extract_json(raw_response)
    data = json.loads(cleaned)
    return WorkoutCreate.model_validate(data)


def _build_metrics_summary(db: Session) -> str:
    """Build a text summary of recent metrics for the suggestion prompt."""
    stmt = select(ComputedMetric).order_by(ComputedMetric.date.desc()).limit(30)
    metrics = db.execute(stmt).scalars().all()
    if not metrics:
        return "No previous workout data available. Suggest a beginner full-body workout."

    # Group by exercise
    by_exercise: dict[str, list] = {}
    for m in metrics:
        by_exercise.setdefault(m.exercise_name, []).append(m)

    lines = []
    for name, records in by_exercise.items():
        recent = records[:5]
        lines.append(f"\n{name}:")
        for r in recent:
            lines.append(
                f"  {r.date} — volume: {r.total_volume}, "
                f"e1RM: {r.estimated_1rm}, fatigue: {r.fatigue_score}"
            )
    return "\n".join(lines)


def _profile_summary(db: Session) -> str:
    """A one-line profile blurb to personalize coaching, with safe fallback."""
    try:
        from app.services import exercise_library, profile_service

        p = profile_service.get_or_create(db)
        if not p.onboarded:
            summary = "User has not completed onboarding yet — assume a general beginner."
        else:
            goal = exercise_library.GOALS.get(p.goal, p.goal)
            level = exercise_library.EXPERIENCE_LEVELS.get(p.experience_level, p.experience_level)
            style = exercise_library.STYLES.get(p.preferred_style, p.preferred_style)
            equip = ", ".join(profile_service.equipment_list(p))
            name = f"{p.name}, " if p.name else ""
            summary = (
                f"User profile: {name}goal = {goal}, level = {level}, "
                f"trains {p.training_frequency}x/week, style = {style}, equipment = {equip}."
            )
        goals = _active_goals(db)
        if goals:
            summary += (
                f" The user is actively working toward these goals: {goals}. "
                "Where it fits, include accessory or skill work that moves them toward these goals."
            )
        return summary
    except Exception:
        return ""


def _active_goals(db: Session) -> str:
    try:
        from app.db.models import Goal

        rows = db.execute(select(Goal.title).where(Goal.done.is_(False))).scalars().all()
        return ", ".join(rows[:8])
    except Exception:
        return ""


def suggest_workout(db: Session) -> SuggestionResponse:
    summary = _build_metrics_summary(db)
    profile = _profile_summary(db)
    user_msg = f"{profile}\n\nRecent training metrics:\n{summary}"
    raw_response = _call_llm(SUGGEST_SYSTEM_PROMPT, user_msg, temperature=0.7)
    cleaned = _extract_json(raw_response)
    data = json.loads(cleaned)
    return SuggestionResponse.model_validate(data)


CHAT_SYSTEM_PROMPT = """\
You are CoGym AI Coach — a knowledgeable, motivating fitness assistant. You help users \
with workout planning, exercise form tips, nutrition basics, and training questions.

You have access to the user's recent workout data (provided below). Use it to give \
personalized advice. Be concise, encouraging, and practical. Use a gym-bro friendly tone.

IMPORTANT — Workout Logging:
You CAN log workouts for users! If the user describes exercises they did or asks you to \
log a workout, start your reply with exactly "LOG_IT" on its own line, then continue \
with your normal encouraging reply on the next line.

Only use LOG_IT when the user is clearly describing a completed workout or explicitly \
asking you to log. Do NOT use it for questions, advice, or hypothetical workouts.

Recent workout context:
{context}

Respond naturally — do NOT return JSON.
"""


def _coach_state(db: Session) -> str:
    """One-line snapshot of the user's current state so the chat coach is situationally aware."""
    try:
        from app.services import coach_service

        ins = coach_service.get_insights(db)
        parts = []
        if ins.block_label:
            parts.append(f"training block: {ins.block_label}")
        if ins.week_streak:
            parts.append(f"{ins.week_streak}-week streak")
        parts.append(f"{ins.week_sessions}/{ins.weekly_goal} sessions this week")
        if ins.current_streak:
            parts.append(f"{ins.current_streak}-day streak")
        if ins.deload_suggested:
            parts.append("a deload week is recommended (5+ hard weeks in a row)")
        if ins.plateau_exercise:
            parts.append(f"{ins.plateau_exercise} has plateaued (no new best in 3 sessions)")
        if ins.prs_this_week:
            parts.append("new PRs this week: " + ", ".join(ins.prs_this_week[:3]))
        # Weekly volume balance so the coach can advise where to add/trim sets.
        vol = coach_service.get_volume_landmarks(db)
        over = [m.muscle for m in vol.muscles if m.status == "high"]
        under = [m.muscle for m in vol.muscles if 0 < m.sets < 10]
        if over:
            parts.append("over the productive volume range on " + ", ".join(over[:2]))
        if under:
            parts.append("low weekly volume on " + ", ".join(under[:2]))
        return ("Current training state: " + "; ".join(parts) + ".") if parts else ""
    except Exception:
        return ""


def _build_chat_context(db: Session) -> str:
    """Build a concise workout context summary for the chat."""
    stmt = select(Workout).order_by(Workout.date.desc()).limit(5)
    recent_workouts = db.execute(stmt).scalars().all()

    if not recent_workouts:
        return "No workouts logged yet. This user is just getting started."

    lines = []
    for w in recent_workouts:
        exercises_str = ", ".join(f"{e.name} {e.sets}x{e.reps}@{e.weight}kg" for e in w.exercises)
        lines.append(f"  {w.date}: {exercises_str}")

    # Get PR info
    pr_stmt = select(ComputedMetric.exercise_name, func.max(ComputedMetric.estimated_1rm)).group_by(
        ComputedMetric.exercise_name
    )
    prs = db.execute(pr_stmt).all()
    if prs:
        pr_lines = [f"  {name}: {e1rm:.1f}kg e1RM" for name, e1rm in prs if e1rm]
        lines.append("\nPersonal records:")
        lines.extend(pr_lines)

    # Count total workouts
    total = db.execute(select(func.count(Workout.id))).scalar()
    lines.insert(0, f"Total workouts: {total}")
    lines.insert(1, "\nRecent sessions:")

    return "\n".join(lines)


def chat_with_context(message: str, history: list[dict], db: Session) -> ChatResponse:
    import logging

    logger = logging.getLogger(__name__)

    context = f"{_profile_summary(db)}\n{_coach_state(db)}\n\n{_build_chat_context(db)}"
    system_prompt = CHAT_SYSTEM_PROMPT.format(context=context)

    messages = [{"role": "system", "content": system_prompt}]
    for msg in history[-10:]:
        messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
    messages.append({"role": "user", "content": message})

    kwargs: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.7,
    }
    if settings.llm_api_base:
        kwargs["api_base"] = settings.llm_api_base
    if settings.llm_api_key:
        kwargs["api_key"] = settings.llm_api_key

    response = litellm.completion(**kwargs)
    reply = response.choices[0].message.content.strip()

    # Detect LOG_IT signal — if present, parse the USER's original message
    action_taken = None
    if reply.upper().startswith("LOG_IT"):
        # Strip the LOG_IT line, keep the rest as the coach reply
        lines = reply.split("\n", 1)
        reply = lines[1].strip() if len(lines) > 1 else "Got it logged for you, bro!"

        try:
            from app.db.models import Exercise as ExerciseModel
            from app.db.models import Workout as WorkoutModel
            from app.services.metrics_engine import compute_and_store_metrics

            # Parse the USER's original message (not the LLM's rewording)
            parsed = parse_workout(message)
            workout = WorkoutModel(date=parsed.date, raw_input=message)
            for ex_data in parsed.exercises:
                workout.exercises.append(
                    ExerciseModel(
                        name=ex_data.name,
                        sets=ex_data.sets,
                        reps=ex_data.reps,
                        weight=ex_data.weight,
                        rpe=ex_data.rpe,
                    )
                )
            db.add(workout)
            db.flush()
            compute_and_store_metrics(db, workout.exercises, workout.date)
            db.commit()
            try:
                from app.services import achievements, profile_service

                profile = profile_service.get_or_create(db)
                achievements.check_achievements(db, profile)
                db.commit()
            except Exception:
                logger.exception("Achievement check failed in chat log")
                db.rollback()
            action_taken = f"workout_logged:{workout.date}"
        except Exception as exc:
            logger.exception("Chat workout logging failed: %s", exc)
            reply += "\n\n(Heads up — I tried to log it but the parser had trouble. Try logging it manually in the sidebar.)"

    return ChatResponse(reply=reply, action_taken=action_taken)
