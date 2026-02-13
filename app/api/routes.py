import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ComputedMetric, Exercise, Workout
from app.schemas.workout import (
    MetricResponse,
    SuggestionResponse,
    WorkoutLogRequest,
    WorkoutResponse,
)
from app.services.llm_service import parse_workout, suggest_workout
from app.services.metrics_engine import compute_and_store_metrics

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

DB = Annotated[Session, Depends(get_db)]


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

    workout = Workout(date=parsed.date, raw_input=req.text)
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

    db.add(workout)
    db.flush()
    compute_and_store_metrics(db, workout.exercises, workout.date)
    db.commit()
    db.refresh(workout)
    return workout


@router.get("/workouts", response_model=list[WorkoutResponse])
def list_workouts(db: DB):
    stmt = select(Workout).order_by(Workout.date.desc())
    return db.execute(stmt).scalars().all()


@router.get("/workouts/{workout_id}", response_model=WorkoutResponse)
def get_workout(workout_id: int, db: DB):
    workout = db.get(Workout, workout_id)
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    return workout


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


@router.post("/suggest", response_model=SuggestionResponse)
def suggest(db: DB):
    try:
        return suggest_workout(db)
    except Exception as e:
        logger.exception("LLM suggestion failed")
        raise HTTPException(status_code=502, detail=f"LLM service error: {e}") from e
