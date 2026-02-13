from datetime import date
from unittest.mock import patch

from app.db.models import Exercise, Workout
from app.schemas.workout import ExerciseBase, SuggestedExercise, SuggestionResponse, WorkoutCreate


class TestListWorkouts:
    def test_empty(self, client):
        resp = client.get("/api/workouts")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_workouts(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15), raw_input="test workout")
        workout.exercises.append(Exercise(name="bench press", sets=4, reps=8, weight=80.0))
        db_session.add(workout)
        db_session.commit()

        resp = client.get("/api/workouts")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["date"] == "2025-01-15"
        assert len(data[0]["exercises"]) == 1


class TestGetWorkout:
    def test_not_found(self, client):
        resp = client.get("/api/workouts/999")
        assert resp.status_code == 404

    def test_found(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15), raw_input="test")
        db_session.add(workout)
        db_session.commit()

        resp = client.get(f"/api/workouts/{workout.id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == workout.id


class TestLogWorkout:
    @patch("app.api.routes.parse_workout")
    def test_success(self, mock_parse, client):
        mock_parse.return_value = WorkoutCreate(
            date=date(2025, 1, 15),
            exercises=[ExerciseBase(name="pullups", sets=3, reps=10, weight=0.0)],
        )
        resp = client.post("/api/workouts", json={"text": "3x10 pullups"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == "2025-01-15"
        assert data["exercises"][0]["name"] == "pullups"

    @patch("app.api.routes.parse_workout", side_effect=Exception("LLM down"))
    def test_llm_failure_returns_502(self, mock_parse, client):
        resp = client.post("/api/workouts", json={"text": "whatever"})
        assert resp.status_code == 502


class TestListExerciseNames:
    def test_empty(self, client):
        resp = client.get("/api/exercises/names")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_distinct_names(self, client, db_session):
        for name in ["bench press", "squat", "bench press"]:
            w = Workout(date=date(2025, 1, 15))
            w.exercises.append(Exercise(name=name, sets=3, reps=5, weight=100.0))
            db_session.add(w)
        db_session.commit()

        resp = client.get("/api/exercises/names")
        assert resp.status_code == 200
        names = resp.json()
        assert sorted(names) == ["bench press", "squat"]


class TestGetMetrics:
    def test_empty(self, client):
        resp = client.get("/api/metrics/bench press")
        assert resp.status_code == 200
        assert resp.json() == []


class TestSuggest:
    @patch("app.api.routes.suggest_workout")
    def test_success(self, mock_suggest, client):
        mock_suggest.return_value = SuggestionResponse(
            exercises=[
                SuggestedExercise(name="squat", sets=4, reps=6, weight=125.0, reasoning="test"),
            ],
            overall_reasoning="Progressive overload week",
        )
        resp = client.post("/api/suggest")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["exercises"]) == 1
        assert data["overall_reasoning"] == "Progressive overload week"

    @patch("app.api.routes.suggest_workout", side_effect=Exception("LLM error"))
    def test_llm_failure_returns_502(self, mock_suggest, client):
        resp = client.post("/api/suggest")
        assert resp.status_code == 502
