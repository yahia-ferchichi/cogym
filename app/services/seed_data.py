"""Generate 3 weeks of realistic progressive overload seed data."""

import random
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Exercise, Workout
from app.services.metrics_engine import compute_and_store_metrics

# Base weights (week 1) — progress ~2.5kg/week
PUSH_EXERCISES = [
    {"name": "bench press", "sets": 4, "reps": 8, "base_weight": 70.0},
    {"name": "overhead press", "sets": 3, "reps": 10, "base_weight": 40.0},
    {"name": "tricep dips", "sets": 3, "reps": 12, "base_weight": 0.0},
]

PULL_EXERCISES = [
    {"name": "deadlift", "sets": 4, "reps": 5, "base_weight": 100.0},
    {"name": "barbell row", "sets": 4, "reps": 8, "base_weight": 60.0},
    {"name": "pullups", "sets": 3, "reps": 8, "base_weight": 0.0},
]

LEG_EXERCISES = [
    {"name": "squat", "sets": 4, "reps": 6, "base_weight": 90.0},
    {"name": "romanian deadlift", "sets": 3, "reps": 10, "base_weight": 70.0},
    {"name": "leg press", "sets": 3, "reps": 12, "base_weight": 120.0},
]

# Day-of-week → exercise plan: Mon=0, Tue=1, Wed=2, Thu=3, Fri=4
DAY_PLAN = {
    0: PUSH_EXERCISES,  # Monday — Push
    1: PULL_EXERCISES,  # Tuesday — Pull
    2: LEG_EXERCISES,  # Wednesday — Legs
    3: PUSH_EXERCISES,  # Thursday — Push
    4: PULL_EXERCISES,  # Friday — Pull
}


def generate_seed_data(db: Session) -> int:
    """Insert 3 weeks (15 sessions) of progressive overload data. Returns count of workouts."""
    existing = db.execute(select(Workout)).scalars().first()
    if existing:
        return 0

    today = date.today()
    # Start 3 weeks ago on Monday
    days_since_monday = today.weekday()
    start_monday = today - timedelta(days=days_since_monday + 14)

    random.seed(42)
    workout_count = 0

    for week in range(3):
        for weekday, exercises_template in DAY_PLAN.items():
            workout_date = start_monday + timedelta(weeks=week, days=weekday)
            if workout_date > today:
                continue

            workout = Workout(
                date=workout_date,
                raw_input=f"Seed data — Week {week + 1}, {'Push' if weekday in (0, 3) else 'Pull' if weekday in (1, 4) else 'Legs'}",
            )

            exercises = []
            for tmpl in exercises_template:
                # Bodyweight moves (base 0) stay at 0 — they don't gain external load,
                # so they shouldn't show a misleading kg "1RM" PR.
                weight = tmpl["base_weight"] + (week * 2.5) if tmpl["base_weight"] > 0 else 0.0
                rpe = round(random.uniform(7.0, 9.0), 1)

                ex = Exercise(
                    name=tmpl["name"],
                    sets=tmpl["sets"],
                    reps=tmpl["reps"],
                    weight=weight,
                    rpe=rpe,
                )
                workout.exercises.append(ex)
                exercises.append(ex)

            db.add(workout)
            db.flush()
            compute_and_store_metrics(db, exercises, workout_date)
            workout_count += 1

    db.commit()
    return workout_count
