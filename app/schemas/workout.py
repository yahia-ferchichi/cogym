from datetime import date, datetime

from pydantic import BaseModel

# --- Exercise schemas ---


class ExerciseBase(BaseModel):
    name: str
    sets: int
    reps: int
    weight: float
    rpe: float | None = None


class ExerciseResponse(ExerciseBase):
    id: int
    model_config = {"from_attributes": True}


# --- Workout schemas ---


class WorkoutCreate(BaseModel):
    date: date
    exercises: list[ExerciseBase]


class WorkoutLogRequest(BaseModel):
    text: str


class WorkoutResponse(BaseModel):
    id: int
    date: date
    raw_input: str | None
    created_at: datetime
    exercises: list[ExerciseResponse]
    model_config = {"from_attributes": True}


# --- Metrics schemas ---


class MetricResponse(BaseModel):
    id: int
    exercise_name: str
    date: date
    estimated_1rm: float | None
    total_volume: float | None
    fatigue_score: float | None
    model_config = {"from_attributes": True}


# --- Suggestion schemas ---


class SuggestedExercise(BaseModel):
    name: str
    sets: int
    reps: int
    weight: float
    reasoning: str | None = None


class SuggestionResponse(BaseModel):
    exercises: list[SuggestedExercise]
    overall_reasoning: str
