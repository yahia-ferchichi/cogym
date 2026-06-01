"""Achievement engine — honest celebrations of real progress.

Achievements are evaluated against the full history after every logged workout.
We only ever *unlock* (never revoke), and each unlock returns to the caller so the
UI can celebrate it. Grounded in self-determination theory: visible competence and
progress fuel intrinsic motivation far better than streaks-as-pressure alone.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Achievement, UserProfile
from app.services import analytics

# key -> (icon, title, description, predicate(db, profile) -> bool)
_DEFINITIONS = [
    ("first_workout", "🎯", "First Rep", "Logged your very first workout."),
    ("workouts_10", "💪", "Getting Serious", "Logged 10 workouts."),
    ("workouts_25", "🔥", "Committed", "Logged 25 workouts."),
    ("workouts_50", "⚡", "Iron Habit", "Logged 50 workouts."),
    ("workouts_100", "🏆", "Centurion", "Logged 100 workouts."),
    ("streak_3", "✨", "On a Roll", "Hit a 3-day training streak."),
    ("streak_7", "🌟", "Unstoppable", "Hit a 7-day training streak."),
    ("streak_14", "👑", "Relentless", "Hit a 14-day training streak."),
    ("week_goal", "✅", "Goal Crusher", "Met your weekly training goal."),
    ("volume_10k", "🏋️", "Ten Tonne Week", "Moved 10,000 kg in a single week."),
    ("volume_25k", "🦬", "Volume Beast", "Moved 25,000 kg in a single week."),
    ("week_streak_4", "📅", "Monthly Machine", "Hit your weekly goal 4 weeks running."),
    ("body_logged", "⚖️", "Tracking It", "Logged your bodyweight."),
    ("routine_saved", "📋", "The Architect", "Saved a reusable routine."),
    ("first_pr", "📈", "New PR!", "Set your first personal record."),
]


def _earned(db: Session, key: str, profile: UserProfile) -> bool:
    total = analytics.total_workouts(db)
    if key == "first_workout":
        return total >= 1
    if key == "workouts_10":
        return total >= 10
    if key == "workouts_25":
        return total >= 25
    if key == "workouts_50":
        return total >= 50
    if key == "workouts_100":
        return total >= 100
    if key == "streak_3":
        return analytics.current_streak(db) >= 3 or analytics.longest_streak(db) >= 3
    if key == "streak_7":
        return analytics.current_streak(db) >= 7 or analytics.longest_streak(db) >= 7
    if key == "streak_14":
        return analytics.current_streak(db) >= 14 or analytics.longest_streak(db) >= 14
    if key == "week_goal":
        return analytics.sessions_in_week(db) >= max(1, profile.training_frequency)
    if key == "volume_10k":
        return analytics.volume_in_week(db) >= 10_000
    if key == "volume_25k":
        return analytics.volume_in_week(db) >= 25_000
    if key == "week_streak_4":
        return analytics.week_streak(db, max(1, profile.training_frequency)).get("week_streak", 0) >= 4
    if key == "body_logged":
        from app.db.models import BodyMetric

        return db.execute(select(func.count(BodyMetric.id))).scalar() > 0
    if key == "routine_saved":
        from app.db.models import Routine

        return db.execute(select(func.count(Routine.id))).scalar() > 0
    if key == "first_pr":
        # Honest: a PR requires a *measurable* lift (e1RM > 0). The old `total >= 2`
        # fallback handed out "New PR!" for merely logging twice — even to a
        # bodyweight-only user who'd set no measurable record.
        from app.db.models import ComputedMetric

        return (
            db.execute(
                select(func.count(ComputedMetric.id)).where(ComputedMetric.estimated_1rm > 0)
            ).scalar()
            or 0
        ) > 0
    return False


def unlocked_keys(db: Session) -> set[str]:
    return set(db.execute(select(Achievement.key)).scalars().all())


def check_achievements(db: Session, profile: UserProfile) -> list[Achievement]:
    """Unlock any newly-earned achievements. Returns the freshly unlocked ones."""
    already = unlocked_keys(db)
    newly: list[Achievement] = []
    for key, icon, title, desc in _DEFINITIONS:
        if key in already:
            continue
        try:
            earned = _earned(db, key, profile)
        except Exception:
            earned = False
        if earned:
            ach = Achievement(key=key, title=title, description=desc, icon=icon)
            db.add(ach)
            newly.append(ach)
    if newly:
        db.flush()
    return newly


def list_achievements(db: Session) -> list[Achievement]:
    return list(
        db.execute(select(Achievement).order_by(Achievement.unlocked_at.desc())).scalars().all()
    )


def all_definitions() -> list[dict]:
    """Every achievement (for showing locked ones in the UI)."""
    return [
        {"key": k, "icon": i, "title": t, "description": d} for k, i, t, d in _DEFINITIONS
    ]
