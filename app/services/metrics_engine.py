from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ComputedMetric, Exercise


def compute_total_volume(sets: int, reps: int, weight: float) -> float:
    return sets * reps * weight


def compute_e1rm(weight: float, reps: int) -> float:
    """Epley formula: weight * (1 + reps / 30)."""
    if reps <= 0 or weight <= 0:
        return 0.0
    return weight * (1 + reps / 30)


def compute_fatigue_score(db: Session, exercise_name: str) -> float | None:
    """Mean total_volume of the last 5 sessions for this exercise."""
    stmt = (
        select(ComputedMetric.total_volume)
        .where(ComputedMetric.exercise_name == exercise_name)
        .where(ComputedMetric.total_volume.isnot(None))
        .order_by(ComputedMetric.date.desc())
        .limit(5)
    )
    rows = db.execute(stmt).scalars().all()
    if not rows:
        return None
    return sum(rows) / len(rows)


def compute_and_store_metrics(
    db: Session, exercises: list[Exercise], workout_date: date
) -> list[ComputedMetric]:
    """Compute metrics for each exercise and persist them."""
    metrics = []
    for ex in exercises:
        details = list(getattr(ex, "set_details", []) or [])
        if details:
            # Per-set logging: exact volume (sum) and best e1RM (max across sets).
            volume = sum(s.reps * s.weight for s in details)
            e1rm = max((compute_e1rm(s.weight, s.reps) for s in details), default=0.0)
        else:
            volume = compute_total_volume(ex.sets, ex.reps, ex.weight)
            e1rm = compute_e1rm(ex.weight, ex.reps)

        # Store the metric first so fatigue includes this session
        metric = ComputedMetric(
            exercise_name=ex.name,
            date=workout_date,
            estimated_1rm=round(e1rm, 2),
            total_volume=round(volume, 2),
        )
        db.add(metric)
        db.flush()

        fatigue = compute_fatigue_score(db, ex.name)
        metric.fatigue_score = round(fatigue, 2) if fatigue is not None else None
        metrics.append(metric)

    return metrics
