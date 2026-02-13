import json

import litellm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import ComputedMetric
from app.schemas.workout import SuggestionResponse, WorkoutCreate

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
- If RPE is not mentioned, set it to null.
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


def suggest_workout(db: Session) -> SuggestionResponse:
    summary = _build_metrics_summary(db)
    user_msg = f"Recent training metrics:\n{summary}"
    raw_response = _call_llm(SUGGEST_SYSTEM_PROMPT, user_msg, temperature=0.7)
    cleaned = _extract_json(raw_response)
    data = json.loads(cleaned)
    return SuggestionResponse.model_validate(data)
