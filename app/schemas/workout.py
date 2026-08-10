from datetime import date, datetime

from pydantic import BaseModel

# --- Exercise schemas ---


class ExerciseBase(BaseModel):
    name: str
    sets: int
    reps: int
    weight: float = 0.0
    rpe: float | None = None


class ExerciseUpdate(BaseModel):
    name: str | None = None
    sets: int | None = None
    reps: int | None = None
    weight: float | None = None
    rpe: float | None = None


class SetResponse(BaseModel):
    set_number: int
    reps: int
    weight: float
    rpe: float | None = None
    model_config = {"from_attributes": True}


class ExerciseResponse(ExerciseBase):
    id: int
    set_details: list[SetResponse] = []
    model_config = {"from_attributes": True}


# --- Per-set ("detailed") logging ---


class LoggedSet(BaseModel):
    reps: int
    weight: float = 0.0
    rpe: float | None = None


class LoggedExercise(BaseModel):
    name: str
    sets: list[LoggedSet]


class LogDetailedRequest(BaseModel):
    exercises: list[LoggedExercise]
    entry_date: date | None = None


# --- Workout schemas ---


class WorkoutCreate(BaseModel):
    date: date
    exercises: list[ExerciseBase]


class WorkoutLogRequest(BaseModel):
    text: str


class LogSessionRequest(BaseModel):
    """Log a workout the user has reviewed/edited (validating what they actually did)."""

    exercises: list[ExerciseBase]
    entry_date: date | None = None  # defaults to today server-side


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


# --- Chat schemas ---


class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []


class ChatResponse(BaseModel):
    reply: str
    action_taken: str | None = None


# --- Profile schemas ---


class ProfileBase(BaseModel):
    name: str = ""
    goal: str = "general_fitness"
    experience_level: str = "beginner"
    training_frequency: int = 3
    equipment: list[str] = ["bodyweight"]
    preferred_style: str = "full_body"
    units: str = "kg"


class ProfileUpdate(BaseModel):
    name: str | None = None
    goal: str | None = None
    experience_level: str | None = None
    training_frequency: int | None = None
    equipment: list[str] | None = None
    preferred_style: str | None = None
    units: str | None = None


class ProfileResponse(ProfileBase):
    id: int
    onboarded: bool
    is_premium: bool
    model_config = {"from_attributes": True}


# --- Routine schemas ---


class RoutineExerciseIn(BaseModel):
    name: str
    sets: int = 3
    reps: int = 10


class RoutineCreate(BaseModel):
    name: str
    exercises: list[RoutineExerciseIn]


class RoutineResponse(BaseModel):
    id: int
    name: str
    exercises: list[RoutineExerciseIn]


# --- Goal schemas ---


class GoalCreate(BaseModel):
    title: str
    kind: str = "skill"


class GoalUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None


class GoalResponse(BaseModel):
    id: int
    title: str
    kind: str
    done: bool
    model_config = {"from_attributes": True}


# --- Achievement schemas ---


class AchievementResponse(BaseModel):
    key: str
    title: str
    description: str
    icon: str
    unlocked_at: datetime
    model_config = {"from_attributes": True}


# --- Coach / Today schemas ---


class PlannedExercise(BaseModel):
    name: str
    sets: int
    reps: int  # for a hold (is_hold=True) this is seconds, not repetitions
    target_weight: float | None = None
    note: str | None = None
    is_hold: bool = False


class TodayPlan(BaseModel):
    headline: str
    focus: str  # e.g. "Push", "Legs", "Rest"
    subtitle: str
    readiness: str  # "fresh" | "ready" | "fatigued" | "rest"
    readiness_note: str
    already_trained: bool
    exercises: list[PlannedExercise]


class Milestone(BaseModel):
    label: str
    current: int
    target: int


class BodyMetricCreate(BaseModel):
    weight_kg: float
    note: str | None = None
    # Defaults to today server-side; kept simple since a weigh-in is "now".
    entry_date: date | None = None


class BodyMetricResponse(BaseModel):
    id: int
    date: date
    weight_kg: float
    note: str | None
    model_config = {"from_attributes": True}


class CoachInsights(BaseModel):
    current_streak: int
    longest_streak: int
    week_sessions: int
    weekly_goal: int
    week_volume: float
    volume_trend_pct: float | None  # vs previous week
    total_workouts: int
    prs_this_week: list[str]
    next_milestone: Milestone | None
    weekly_review: str
    # --- Research-driven additions ---
    # Fitness-appropriate streak: consecutive weeks hitting the goal (rest-day safe).
    week_streak: int = 0
    week_streak_at_risk: bool = False
    week_streak_grace_used: bool = False
    longest_week_streak: int = 0
    # Identity-based habit reinforcement (Atomic Habits): each session is a "vote".
    identity_votes: int = 0
    identity_line: str = ""
    streak_message: str = ""
    # Periodization: suggest a lighter week after a long hard run (deload science).
    deload_suggested: bool = False
    deload_note: str = ""
    # Plateau detection: a still-trained lift whose e1RM has stopped progressing.
    plateau_exercise: str = ""
    plateau_note: str = ""
    # Periodization: current training-block (mesocycle) phase + human label.
    block_phase: str = "build"  # "build" | "deload"
    block_label: str = ""


class MuscleVolume(BaseModel):
    muscle: str
    sets: int
    status: str  # "under" | "optimal" | "high"


class VolumeLandmarks(BaseModel):
    """Weekly sets per muscle vs the ~10–20 set hypertrophy landmark."""

    muscles: list[MuscleVolume]
    optimal_low: int = 10
    optimal_high: int = 20
    note: str
