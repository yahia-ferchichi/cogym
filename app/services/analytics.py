"""Pure, deterministic training analytics — the trustworthy numbers behind the coach.

No LLM here. Everything is reproducible math over the workout history so streaks,
volume, PRs and readiness can never hallucinate.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import ComputedMetric, Exercise, Workout


def all_workout_dates(db: Session) -> list[date]:
    """Distinct workout dates, newest first."""
    rows = db.execute(select(Workout.date).distinct().order_by(Workout.date.desc())).scalars().all()
    return list(rows)


def total_workouts(db: Session) -> int:
    return db.execute(select(func.count(Workout.id))).scalar() or 0


def current_streak(db: Session, today: date | None = None) -> int:
    """Consecutive calendar days with a workout, anchored to today or yesterday.

    A one-day grace (yesterday) keeps the streak honest for people who haven't
    trained *yet* today rather than punishing them mid-day.
    """
    today = today or date.today()
    dates = set(all_workout_dates(db))
    if not dates:
        return 0
    if today in dates:
        cursor = today
    elif (today - timedelta(days=1)) in dates:
        cursor = today - timedelta(days=1)
    else:
        return 0

    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def longest_streak(db: Session) -> int:
    dates = sorted(set(all_workout_dates(db)))
    if not dates:
        return 0
    best = run = 1
    for prev, cur in zip(dates, dates[1:], strict=False):
        if (cur - prev).days == 1:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return best


def _week_bounds(ref: date) -> tuple[date, date]:
    monday = ref - timedelta(days=ref.weekday())
    return monday, monday + timedelta(days=6)


def sessions_in_week(db: Session, ref: date | None = None) -> int:
    ref = ref or date.today()
    start, end = _week_bounds(ref)
    return (
        db.execute(
            select(func.count(func.distinct(Workout.date))).where(
                Workout.date >= start, Workout.date <= end
            )
        ).scalar()
        or 0
    )


def volume_in_week(db: Session, ref: date | None = None) -> float:
    ref = ref or date.today()
    start, end = _week_bounds(ref)
    rows = (
        db.execute(
            select(Exercise.sets, Exercise.reps, Exercise.weight)
            .join(Workout, Exercise.workout_id == Workout.id)
            .where(Workout.date >= start, Workout.date <= end)
        )
        .all()
    )
    return float(sum(s * r * w for s, r, w in rows))


def volume_trend_pct(db: Session, ref: date | None = None) -> float | None:
    """This week's volume vs last week's, as a percent change."""
    ref = ref or date.today()
    this_week = volume_in_week(db, ref)
    last_week = volume_in_week(db, ref - timedelta(days=7))
    if last_week <= 0:
        return None
    return round((this_week - last_week) / last_week * 100, 1)


def days_trained_recently(db: Session, lookback: int = 3, today: date | None = None) -> int:
    today = today or date.today()
    start = today - timedelta(days=lookback - 1)
    return (
        db.execute(
            select(func.count(func.distinct(Workout.date))).where(
                Workout.date >= start, Workout.date <= today
            )
        ).scalar()
        or 0
    )


def days_trained_before_today(db: Session, lookback: int = 3, today: date | None = None) -> int:
    """Distinct training days in the `lookback` days *before* today (excludes today)."""
    today = today or date.today()
    start = today - timedelta(days=lookback)
    end = today - timedelta(days=1)
    return (
        db.execute(
            select(func.count(func.distinct(Workout.date))).where(
                Workout.date >= start, Workout.date <= end
            )
        ).scalar()
        or 0
    )


def logged_exercise_names(db: Session) -> set[str]:
    """All exercise names the user has ever logged (lowercased)."""
    rows = db.execute(select(Exercise.name).distinct()).scalars().all()
    return {r.strip().lower() for r in rows}


def active_goal_titles(db: Session) -> list[str]:
    """Titles of goals not yet achieved — used to bias the daily plan."""
    from app.db.models import Goal

    return list(db.execute(select(Goal.title).where(Goal.done.is_(False))).scalars().all())


def trained_today(db: Session, today: date | None = None) -> bool:
    today = today or date.today()
    return db.execute(select(Workout.id).where(Workout.date == today)).first() is not None


def prs_in_week(db: Session, ref: date | None = None) -> list[str]:
    """Exercises whose all-time best e1RM was set during the current week."""
    ref = ref or date.today()
    start, end = _week_bounds(ref)
    # all-time best per exercise
    best_stmt = select(
        ComputedMetric.exercise_name, func.max(ComputedMetric.estimated_1rm)
    ).group_by(ComputedMetric.exercise_name)
    best = {name: e1rm for name, e1rm in db.execute(best_stmt).all() if e1rm}

    prs: list[str] = []
    for name, best_e1rm in best.items():
        # date of that best
        d = db.execute(
            select(func.max(ComputedMetric.date)).where(
                ComputedMetric.exercise_name == name,
                ComputedMetric.estimated_1rm == best_e1rm,
            )
        ).scalar()
        if d and start <= d <= end:
            prs.append(name)
    return prs


def week_streak(db: Session, goal: int, today: date | None = None) -> dict:
    """Consecutive weeks meeting the training goal, with a one-week 'rest week' grace.

    Designed for lifting: rest days never break it, and a single missed week is
    forgiven (the honest, guilt-free version of a streak freeze). The current week
    only counts once the goal is met, but a not-yet-met current week never *breaks*
    an existing streak — it just flags it as at-risk.
    """
    today = today or date.today()
    goal = max(1, goal)

    def sessions(offset: int) -> int:
        return sessions_in_week(db, today - timedelta(days=7 * offset))

    cur = sessions(0)
    streak = 0
    offset = 1
    if cur >= goal:
        streak = 1  # current week already secured

    grace_used = False
    while True:
        s = sessions(offset)
        if s >= goal:
            streak += 1
            offset += 1
        elif not grace_used and streak > 0:
            grace_used = True  # forgive one rest week, keep looking back
            offset += 1
        else:
            break

    at_risk = cur < goal and streak >= 1
    return {
        "week_streak": streak,
        "week_streak_at_risk": at_risk,
        "week_streak_grace_used": grace_used,
        "week_sessions": cur,
        "weekly_goal": goal,
    }


def longest_week_streak(db: Session, goal: int, today: date | None = None) -> int:
    """Best-ever run of consecutive goal-meeting weeks (no grace — the clean record)."""
    today = today or date.today()
    goal = max(1, goal)
    dates = all_workout_dates(db)
    if not dates:
        return 0
    earliest = min(dates)
    weeks_back = (today - earliest).days // 7 + 1
    best = run = 0
    for offset in range(weeks_back, -1, -1):
        if sessions_in_week(db, today - timedelta(days=7 * offset)) >= goal:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def weekly_volume_by_muscle(db: Session, ref: date | None = None) -> dict[str, int]:
    """Total working sets per muscle group this week (via the exercise library map)."""
    from app.services import exercise_library

    ref = ref or date.today()
    start, end = _week_bounds(ref)
    rows = db.execute(
        select(Exercise.name, Exercise.sets)
        .join(Workout, Exercise.workout_id == Workout.id)
        .where(Workout.date >= start, Workout.date <= end)
    ).all()
    counts: dict[str, int] = {}
    for name, sets in rows:
        for muscle in exercise_library.muscles_for(name):
            counts[muscle] = counts.get(muscle, 0) + int(sets)
    return counts


def last_workout(db: Session) -> Workout | None:
    return db.execute(select(Workout).order_by(Workout.date.desc())).scalars().first()


def detect_plateau(
    db: Session,
    today: date | None = None,
    min_sessions: int = 4,
    window: int = 3,
    max_stale_days: int = 35,
) -> dict | None:
    """Find a *currently-trained* lift whose estimated 1RM has stopped progressing.

    A lift plateaus when it hasn't set a new best e1RM in its last `window` logged
    sessions, given enough history (`min_sessions`). Abandoned lifts (last session
    older than `max_stale_days`) are ignored — a plateau is only actionable while
    you're still training the movement. Among stalled lifts the most-trained one
    (the user's main lift) is returned. Bodyweight moves (e1RM 0) are excluded.
    """
    today = today or date.today()
    rows = db.execute(
        select(ComputedMetric.exercise_name, ComputedMetric.date, ComputedMetric.estimated_1rm)
        .where(ComputedMetric.estimated_1rm > 0)
        .order_by(ComputedMetric.date)
    ).all()
    # exercise -> {date: best e1RM that day} (collapse multiple same-day entries)
    series: dict[str, dict[date, float]] = {}
    for name, d, e1rm in rows:
        by_date = series.setdefault(name, {})
        by_date[d] = max(by_date.get(d, 0.0), e1rm)

    best: dict | None = None
    for name, by_date in series.items():
        points = sorted(by_date.items())  # [(date, e1rm)] ascending
        if len(points) < min_sessions:
            continue
        if (today - points[-1][0]).days > max_stale_days:
            continue  # not a live plateau
        recent = points[-window:]
        before = points[:-window]
        if not before:
            continue
        best_recent = max(e for _, e in recent)
        best_before = max(e for _, e in before)
        if best_recent <= best_before + 1e-6:  # no new e1RM in the last `window` sessions
            cand = {"exercise": name, "e1rm": round(best_before, 1), "sessions": len(points)}
            if best is None or cand["sessions"] > best["sessions"]:
                best = cand
    return best


def last_set_for_exercise(db: Session, exercise_name: str) -> Exercise | None:
    """Most recent logged set of an exercise (by workout date)."""
    return (
        db.execute(
            select(Exercise)
            .join(Workout, Exercise.workout_id == Workout.id)
            .where(func.lower(Exercise.name) == exercise_name.lower())
            .order_by(Workout.date.desc(), Exercise.id.desc())
        )
        .scalars()
        .first()
    )
