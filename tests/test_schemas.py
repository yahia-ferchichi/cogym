from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.workout import ExerciseBase, SuggestionResponse, WorkoutCreate


class TestExerciseBase:
    def test_valid(self):
        ex = ExerciseBase(name="bench press", sets=4, reps=8, weight=80.0)
        assert ex.name == "bench press"
        assert ex.rpe is None

    def test_with_rpe(self):
        ex = ExerciseBase(name="squat", sets=3, reps=5, weight=120.0, rpe=8.5)
        assert ex.rpe == 8.5

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            ExerciseBase(name="squat", sets=3, reps=5)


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
