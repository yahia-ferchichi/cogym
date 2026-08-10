import json
import logging
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import BodyMetric, ComputedMetric, Exercise, ExerciseSet, Goal, Routine, Workout
from app.schemas.workout import (
    AchievementResponse,
    BodyMetricCreate,
    BodyMetricResponse,
    ChatRequest,
    ChatResponse,
    CoachInsights,
    ExerciseBase,
    ExerciseResponse,
    ExerciseUpdate,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
    LogDetailedRequest,
    LogSessionRequest,
    MetricResponse,
    ProfileResponse,
    ProfileUpdate,
    RoutineCreate,
    RoutineResponse,
    SuggestionResponse,
    TodayPlan,
    VolumeLandmarks,
    WorkoutCreate,
    WorkoutLogRequest,
    WorkoutResponse,
)
from app.services import (
    achievements,
    analytics,
    coach_service,
    exercise_library,
    profile_service,
    share_card,
)
from app.services.llm_service import chat_with_context, parse_workout, suggest_workout
from app.services.metrics_engine import compute_and_store_metrics

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

DB = Annotated[Session, Depends(get_db)]


def _workout_for_date(db: Session, target: date, raw_input: str) -> Workout:
    """Reuse the existing workout for a date, or create one. Keeps a training day
    as a single entry so re-logging (or a second session) doesn't spawn duplicate
    workouts that inflate total_workouts / clutter the recent list. Matches the
    accept-plan path, which already merges by date."""
    existing = db.execute(select(Workout).where(Workout.date == target)).scalars().first()
    if existing:
        return existing
    workout = Workout(date=target, raw_input=raw_input)
    db.add(workout)
    return workout


@router.post("/workouts", response_model=WorkoutResponse)
def log_workout(req: WorkoutLogRequest, db: DB):
    try:
        parsed = parse_workout(req.text)
    except json.JSONDecodeError as err:
        raise HTTPException(
            status_code=422, detail="LLM returned invalid JSON. Try rephrasing."
        ) from err
    except ValidationError as e:
        raise HTTPException(
            status_code=422, detail=f"LLM output failed validation: {e.error_count()} errors"
        ) from e
    except Exception as e:
        logger.exception("LLM parsing failed")
        raise HTTPException(status_code=502, detail=f"LLM service error: {e}") from e

    workout = _workout_for_date(db, parsed.date, req.text)
    for ex_data in parsed.exercises:
        workout.exercises.append(
            Exercise(
                name=ex_data.name,
                sets=ex_data.sets,
                reps=ex_data.reps,
                weight=ex_data.weight,
                rpe=ex_data.rpe,
            )
        )
    db.flush()
    compute_and_store_metrics(db, workout.exercises, workout.date)
    db.commit()
    _unlock_achievements(db)
    db.refresh(workout)
    return workout


@router.post("/workouts/parse", response_model=WorkoutCreate)
def parse_only(req: WorkoutLogRequest, db: DB):
    """Parse free-text into structured exercises WITHOUT saving, so the user can
    review/fix the AI's interpretation before committing (no silent bad data)."""
    try:
        return parse_workout(req.text)
    except json.JSONDecodeError as err:
        raise HTTPException(status_code=422, detail="LLM returned invalid JSON. Try rephrasing.") from err
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output failed validation: {e.error_count()} errors") from e
    except Exception as e:
        logger.exception("LLM parsing failed")
        raise HTTPException(status_code=502, detail=f"LLM service error: {e}") from e


def _unlock_achievements(db: Session) -> None:
    """Evaluate and persist any newly-earned achievements. Best-effort."""
    try:
        profile = profile_service.get_or_create(db)
        achievements.check_achievements(db, profile)
        db.commit()
    except Exception:
        logger.exception("Achievement check failed")
        db.rollback()


@router.get("/workouts", response_model=list[WorkoutResponse])
def list_workouts(db: DB):
    stmt = select(Workout).order_by(Workout.date.desc())
    return db.execute(stmt).scalars().all()


@router.get("/workouts/by-date/{date_str}", response_model=WorkoutResponse | None)
def get_workout_by_date(date_str: str, db: DB):
    try:
        target_date = date.fromisoformat(date_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.") from e
    stmt = select(Workout).where(Workout.date == target_date)
    workout = db.execute(stmt).scalars().first()
    if not workout:
        return None
    return workout


@router.get("/workouts/{workout_id}", response_model=WorkoutResponse)
def get_workout(workout_id: int, db: DB):
    workout = db.get(Workout, workout_id)
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    return workout


@router.post("/workouts/create-empty", response_model=WorkoutResponse)
def create_empty_workout(date_str: str, db: DB):
    try:
        target_date = date.fromisoformat(date_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.") from e

    existing = db.execute(select(Workout).where(Workout.date == target_date)).scalars().first()
    if existing:
        return existing

    workout = Workout(date=target_date)
    db.add(workout)
    db.commit()
    db.refresh(workout)
    return workout


@router.post("/workouts/{workout_id}/exercises", response_model=ExerciseResponse)
def add_exercise_to_workout(workout_id: int, exercise: ExerciseBase, db: DB):
    workout = db.get(Workout, workout_id)
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")

    ex = Exercise(
        workout_id=workout_id,
        name=exercise.name,
        sets=exercise.sets,
        reps=exercise.reps,
        weight=exercise.weight,
        rpe=exercise.rpe,
    )
    db.add(ex)
    db.flush()
    compute_and_store_metrics(db, [ex], workout.date)
    db.commit()
    _unlock_achievements(db)
    db.refresh(ex)
    return ex


@router.put("/exercises/{exercise_id}", response_model=ExerciseResponse)
def update_exercise(exercise_id: int, update: ExerciseUpdate, db: DB):
    exercise = db.get(Exercise, exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    update_data = update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(exercise, field, value)

    db.flush()
    compute_and_store_metrics(db, [exercise], exercise.workout.date)
    db.commit()
    db.refresh(exercise)
    return exercise


@router.delete("/exercises/{exercise_id}")
def delete_exercise(exercise_id: int, db: DB):
    exercise = db.get(Exercise, exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    db.delete(exercise)
    db.commit()
    return {"detail": "Exercise deleted"}


@router.delete("/workouts/{workout_id}")
def delete_workout(workout_id: int, db: DB):
    """Delete a workout (and its computed metrics for that day) — fix a mis-log."""
    workout = db.get(Workout, workout_id)
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    names = {e.name for e in workout.exercises}
    if names:
        stale = (
            db.execute(
                select(ComputedMetric).where(
                    ComputedMetric.date == workout.date,
                    ComputedMetric.exercise_name.in_(names),
                )
            )
            .scalars()
            .all()
        )
        for m in stale:
            db.delete(m)
    db.delete(workout)
    db.commit()
    return {"detail": "Workout deleted"}


@router.get("/export.csv")
def export_csv(db: DB):
    """Export full workout history as CSV (data ownership; read-only)."""
    import csv
    import io

    from fastapi.responses import Response

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "exercise", "sets", "set_number", "reps", "weight_kg", "rpe"])
    workouts = db.execute(select(Workout).order_by(Workout.date.asc())).scalars().all()
    for workout in workouts:
        for ex in workout.exercises:
            details = list(ex.set_details or [])
            if details:
                for s in details:
                    w.writerow([workout.date, ex.name, len(details), s.set_number, s.reps, s.weight, s.rpe or ""])
            else:
                w.writerow([workout.date, ex.name, ex.sets, "", ex.reps, ex.weight, ex.rpe or ""])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=cogym_export.csv"},
    )


@router.get("/metrics/{exercise_name}", response_model=list[MetricResponse])
def get_metrics(exercise_name: str, db: DB):
    stmt = (
        select(ComputedMetric)
        .where(ComputedMetric.exercise_name == exercise_name)
        .order_by(ComputedMetric.date.asc())
    )
    return db.execute(stmt).scalars().all()


@router.get("/exercises/names", response_model=list[str])
def list_exercise_names(db: DB):
    stmt = select(Exercise.name).distinct().order_by(Exercise.name)
    return db.execute(stmt).scalars().all()


@router.get("/exercises/alternatives/{name}")
def exercise_alternatives(name: str, db: DB):
    """Same-muscle swap candidates for a lift, filtered to the user's equipment."""
    profile = profile_service.get_or_create(db)
    eq = profile_service.equipment_list(profile)
    return {"alternatives": exercise_library.alternatives_for(name, eq)}


@router.get("/exercises/rep-bests")
def exercise_rep_bests(db: DB):
    """Best single-set reps per exercise — powers progress bars for rep goals
    (e.g. '15 pull-ups'), the bodyweight analog of the e1RM 'bests'."""
    from sqlalchemy import func

    best: dict[str, int] = {}
    rows = db.execute(
        select(Exercise.name, func.max(ExerciseSet.reps))
        .join(ExerciseSet, ExerciseSet.exercise_id == Exercise.id)
        .group_by(Exercise.name)
    ).all()
    for n, r in rows:
        if r:
            best[n] = int(r)
    # Include summary-row reps for exercises logged without per-set detail.
    for n, r in db.execute(select(Exercise.name, func.max(Exercise.reps)).group_by(Exercise.name)).all():
        if r and int(r) > best.get(n, 0):
            best[n] = int(r)
    return best


@router.get("/exercises/bests")
def exercise_bests(db: DB):
    """All-time best e1RM per exercise — powers 'your best' badges in Explore."""
    from sqlalchemy import func

    rows = db.execute(
        select(ComputedMetric.exercise_name, func.max(ComputedMetric.estimated_1rm)).group_by(
            ComputedMetric.exercise_name
        )
    ).all()
    return {name: round(e1rm, 1) for name, e1rm in rows if e1rm}


@router.get("/exercises/best-set/{exercise_name}")
def best_set(exercise_name: str, db: DB):
    """Best logged set for an exercise — heaviest, then most reps. Powers rep-PRs
    for bodyweight moves (where e1RM is 0 and otherwise invisible)."""
    from sqlalchemy import func

    name = exercise_name.lower()
    rows = db.execute(
        select(ExerciseSet.reps, ExerciseSet.weight)
        .join(Exercise, ExerciseSet.exercise_id == Exercise.id)
        .where(func.lower(Exercise.name) == name)
    ).all()
    if not rows:
        rows = db.execute(
            select(Exercise.reps, Exercise.weight).where(func.lower(Exercise.name) == name)
        ).all()
    if not rows:
        return None
    best = max(rows, key=lambda r: (r[1], r[0]))  # (weight, reps)
    return {"reps": int(best[0]), "weight": float(best[1])}


@router.post("/exercises/last")
def last_performance(payload: dict, db: DB):
    """Most recent logged set per exercise name — powers 'last time' hints in the editor."""
    out: dict = {}
    for name in payload.get("names", []):
        ex = analytics.last_set_for_exercise(db, name)
        out[name] = None if ex is None else {"weight": ex.weight, "reps": ex.reps, "rpe": ex.rpe}
    return out


@router.post("/suggest", response_model=SuggestionResponse)
def suggest(db: DB):
    try:
        return suggest_workout(db)
    except Exception as e:
        logger.exception("LLM suggestion failed")
        raise HTTPException(status_code=502, detail=f"LLM service error: {e}") from e


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: DB):
    try:
        return chat_with_context(req.message, req.history, db)
    except Exception as e:
        logger.exception("Chat failed")
        raise HTTPException(status_code=502, detail=f"LLM service error: {e}") from e


@router.post("/seed")
def seed_data(db: DB):
    from app.services.seed_data import generate_seed_data

    count = generate_seed_data(db)
    _unlock_achievements(db)
    return {"detail": f"Seeded {count} workouts with example data."}


# --- Profile ---


@router.get("/profile", response_model=ProfileResponse)
def get_profile(db: DB):
    profile = profile_service.get_or_create(db)
    return profile_service.to_dict(profile)


@router.put("/profile", response_model=ProfileResponse)
def update_profile(update: ProfileUpdate, db: DB):
    profile = profile_service.get_or_create(db)
    profile = profile_service.apply_update(db, profile, update.model_dump(exclude_unset=True))
    return profile_service.to_dict(profile)


@router.post("/profile/onboard", response_model=ProfileResponse)
def onboard(update: ProfileUpdate, db: DB):
    profile = profile_service.get_or_create(db)
    profile = profile_service.apply_update(
        db, profile, update.model_dump(exclude_unset=True), mark_onboarded=True
    )
    return profile_service.to_dict(profile)


@router.post("/profile/premium", response_model=ProfileResponse)
def set_premium(payload: dict, db: DB):
    """Toggle Pro. Demo-only until a real payment provider is integrated."""
    profile = profile_service.get_or_create(db)
    profile.is_premium = bool(payload.get("is_premium", True))
    db.commit()
    db.refresh(profile)
    return profile_service.to_dict(profile)


# --- Routines (saved workout templates) ---


@router.get("/routines", response_model=list[RoutineResponse])
def list_routines(db: DB):
    rows = db.execute(select(Routine).order_by(Routine.id.desc())).scalars().all()
    out = []
    for r in rows:
        try:
            ex = json.loads(r.exercises or "[]")
        except json.JSONDecodeError:
            ex = []
        out.append({"id": r.id, "name": r.name, "exercises": ex})
    return out


@router.post("/routines", response_model=RoutineResponse)
def create_routine(routine: RoutineCreate, db: DB):
    ex = [e.model_dump() for e in routine.exercises]
    r = Routine(name=routine.name.strip()[:60] or "My Routine", exercises=json.dumps(ex))
    db.add(r)
    db.commit()
    _unlock_achievements(db)
    db.refresh(r)
    return {"id": r.id, "name": r.name, "exercises": ex}


@router.delete("/routines/{routine_id}")
def delete_routine(routine_id: int, db: DB):
    r = db.get(Routine, routine_id)
    if not r:
        raise HTTPException(status_code=404, detail="Routine not found")
    db.delete(r)
    db.commit()
    return {"detail": "Routine deleted"}


# --- Goals ---


@router.get("/goals", response_model=list[GoalResponse])
def list_goals(db: DB):
    stmt = select(Goal).order_by(Goal.done.asc(), Goal.id.desc())
    return db.execute(stmt).scalars().all()


@router.post("/goals", response_model=GoalResponse)
def create_goal(goal: GoalCreate, db: DB):
    g = Goal(title=goal.title.strip()[:120], kind=goal.kind)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


@router.put("/goals/{goal_id}", response_model=GoalResponse)
def update_goal(goal_id: int, update: GoalUpdate, db: DB):
    g = db.get(Goal, goal_id)
    if not g:
        raise HTTPException(status_code=404, detail="Goal not found")
    data = update.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is not None:
        g.title = data["title"].strip()[:120]
    if "done" in data and data["done"] is not None:
        g.done = data["done"]
    db.commit()
    db.refresh(g)
    return g


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: int, db: DB):
    g = db.get(Goal, goal_id)
    if not g:
        raise HTTPException(status_code=404, detail="Goal not found")
    db.delete(g)
    db.commit()
    return {"detail": "Goal deleted"}


# --- Coach ---


@router.get("/coach/today", response_model=TodayPlan)
def coach_today(db: DB, train: bool = False):
    # train=1 overrides a fatigue-driven rest recommendation with a lighter session
    # (user autonomy — "I feel good today").
    return coach_service.get_today_plan(db, force_train=train)


@router.get("/coach/insights", response_model=CoachInsights)
def coach_insights(db: DB):
    return coach_service.get_insights(db)


@router.get("/coach/volume", response_model=VolumeLandmarks)
def coach_volume(db: DB):
    return coach_service.get_volume_landmarks(db)


@router.get("/coach/suggest-goal")
def coach_suggest_goal(db: DB):
    """A personalized stretch-goal suggestion (or null) to nudge goal-setting."""
    return {"suggestion": coach_service.suggest_goal(db)}


@router.post("/coach/log-session", response_model=WorkoutResponse)
def log_session(req: LogSessionRequest, db: DB):
    """Log a reviewed/edited session — the user's final say on what they actually did.

    The plan is a suggestion; this records reality (skipped lifts removed, weights
    and RPE adjusted). Creates a workout for the date with the given exercises.
    """
    target = req.entry_date or date.today()
    workout = _workout_for_date(db, target, "Reviewed session")
    added = []
    for ex in req.exercises:
        e = Exercise(
            name=ex.name.strip().lower(),
            sets=ex.sets,
            reps=ex.reps,
            weight=ex.weight,
            rpe=ex.rpe,
        )
        workout.exercises.append(e)
        added.append(e)
    db.flush()
    if added:  # only the newly-added lifts — re-logging mustn't recompute existing ones
        compute_and_store_metrics(db, added, target)
    db.commit()
    _unlock_achievements(db)
    db.refresh(workout)
    return workout


@router.post("/coach/log-detailed", response_model=WorkoutResponse)
def log_detailed(req: LogDetailedRequest, db: DB):
    """Log a session with per-set detail (set 1: 80×8, set 2: 80×7…) — the serious-lifter path."""
    target = req.entry_date or date.today()
    workout = _workout_for_date(db, target, "Logged session (per-set)")
    added = []
    for le in req.exercises:
        sets = [s for s in le.sets if s.reps and s.reps > 0]
        if not sets:
            continue
        top = max(sets, key=lambda s: s.weight)  # representative set for the summary row
        ex = Exercise(
            name=le.name.strip().lower(),
            sets=len(sets),
            reps=top.reps,
            weight=top.weight,
            rpe=top.rpe,
        )
        for i, s in enumerate(sets, start=1):
            ex.set_details.append(
                ExerciseSet(set_number=i, reps=s.reps, weight=s.weight, rpe=s.rpe)
            )
        workout.exercises.append(ex)
        added.append(ex)
    db.flush()
    if added:  # only the newly-added lifts — re-logging mustn't recompute existing ones
        compute_and_store_metrics(db, added, target)
    db.commit()
    _unlock_achievements(db)
    db.refresh(workout)
    return workout


@router.post("/coach/accept-plan", response_model=WorkoutResponse)
def accept_plan(db: DB):
    """Create today's workout pre-filled with the coach's recommended exercises."""
    plan = coach_service.get_today_plan(db)
    today = date.today()
    existing = db.execute(select(Workout).where(Workout.date == today)).scalars().first()
    workout = existing or Workout(date=today, raw_input="Coach plan")
    if not existing:
        db.add(workout)
    for pe in plan.exercises:
        workout.exercises.append(
            Exercise(
                name=pe.name,
                sets=pe.sets,
                reps=pe.reps,
                weight=pe.target_weight or 0.0,
                rpe=None,
            )
        )
    db.flush()
    compute_and_store_metrics(db, workout.exercises, today)
    db.commit()
    _unlock_achievements(db)
    db.refresh(workout)
    return workout


# --- Achievements ---


@router.get("/achievements", response_model=list[AchievementResponse])
def list_achievements(db: DB):
    return achievements.list_achievements(db)


@router.get("/share/card.png")
def share_card_png(db: DB):
    from fastapi.responses import Response

    png = share_card.render_card(db)
    return Response(content=png, media_type="image/png")


@router.get("/achievements/all")
def all_achievements(db: DB):
    """Every achievement with an unlocked flag — for showing locked badges."""
    unlocked = achievements.unlocked_keys(db)
    return [
        {**d, "unlocked": d["key"] in unlocked} for d in achievements.all_definitions()
    ]


# --- Body metrics ---


@router.post("/body", response_model=BodyMetricResponse)
def log_bodyweight(entry: BodyMetricCreate, db: DB):
    """Log (or update) today's bodyweight. One entry per date."""
    entry_date = entry.entry_date or date.today()
    existing = db.execute(select(BodyMetric).where(BodyMetric.date == entry_date)).scalars().first()
    if existing:
        existing.weight_kg = entry.weight_kg
        existing.note = entry.note
        db.commit()
        db.refresh(existing)
        return existing
    metric = BodyMetric(date=entry_date, weight_kg=entry.weight_kg, note=entry.note)
    db.add(metric)
    db.commit()
    _unlock_achievements(db)
    db.refresh(metric)
    return metric


@router.get("/body", response_model=list[BodyMetricResponse])
def list_bodyweight(db: DB):
    stmt = select(BodyMetric).order_by(BodyMetric.date.asc())
    return db.execute(stmt).scalars().all()


@router.get("/body/latest", response_model=BodyMetricResponse | None)
def latest_bodyweight(db: DB):
    stmt = select(BodyMetric).order_by(BodyMetric.date.desc())
    return db.execute(stmt).scalars().first()
