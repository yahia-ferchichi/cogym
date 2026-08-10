from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.workout import (
    ChatRequest,
    ChatResponse,
    ExerciseBase,
    ExerciseUpdate,
    SuggestionResponse,
    WorkoutCreate,
)


class TestExerciseBase:
    def test_valid(self):
        ex = ExerciseBase(name="bench press", sets=4, reps=8, weight=80.0)
        assert ex.name == "bench press"
        assert ex.rpe is None

    def test_with_rpe(self):
        ex = ExerciseBase(name="squat", sets=3, reps=5, weight=120.0, rpe=8.5)
        assert ex.rpe == 8.5

    def test_default_weight(self):
        ex = ExerciseBase(name="pullups", sets=3, reps=10)
        assert ex.weight == 0.0

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            ExerciseBase(name="squat", sets=3)


class TestExerciseUpdate:
    def test_partial_update(self):
        update = ExerciseUpdate(weight=85.0)
        data = update.model_dump(exclude_unset=True)
        assert data == {"weight": 85.0}

    def test_empty_update(self):
        update = ExerciseUpdate()
        data = update.model_dump(exclude_unset=True)
        assert data == {}

    def test_full_update(self):
        update = ExerciseUpdate(name="squat", sets=4, reps=6, weight=120.0, rpe=8.0)
        data = update.model_dump(exclude_unset=True)
        assert len(data) == 5


class TestWorkoutCreate:
    def test_valid(self):
        w = WorkoutCreate(
            date=date(2025, 1, 15),
            exercises=[
                ExerciseBase(name="bench press", sets=4, reps=8, weight=80.0),
            ],
        )
        assert len(w.exercises) == 1

    def test_empty_exercises(self):
        w = WorkoutCreate(date=date(2025, 1, 15), exercises=[])
        assert w.exercises == []

    def test_from_dict(self):
        data = {
            "date": "2025-01-15",
            "exercises": [
                {"name": "pullups", "sets": 3, "reps": 10, "weight": 0.0},
            ],
        }
        w = WorkoutCreate.model_validate(data)
        assert w.date == date(2025, 1, 15)


class TestSuggestionResponse:
    def test_valid(self):
        data = {
            "exercises": [
                {
                    "name": "squat",
                    "sets": 4,
                    "reps": 6,
                    "weight": 125.0,
                    "reasoning": "progressive overload",
                },
            ],
            "overall_reasoning": "Push squat volume up",
        }
        s = SuggestionResponse.model_validate(data)
        assert len(s.exercises) == 1
        assert s.overall_reasoning == "Push squat volume up"


class TestChatRequest:
    def test_minimal(self):
        req = ChatRequest(message="How's my progress?")
        assert req.message == "How's my progress?"
        assert req.history == []

    def test_with_history(self):
        req = ChatRequest(
            message="What about volume?",
            history=[
                {"role": "user", "content": "How's my bench?"},
                {"role": "assistant", "content": "Looking good!"},
            ],
        )
        assert len(req.history) == 2


class TestChatResponse:
    def test_basic(self):
        resp = ChatResponse(reply="You're doing great!")
        assert resp.reply == "You're doing great!"
        assert resp.action_taken is None

    def test_with_action(self):
        resp = ChatResponse(reply="Logged!", action_taken="workout_logged")
        assert resp.action_taken == "workout_logged"
