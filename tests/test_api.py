from datetime import date
from unittest.mock import patch

from app.db.models import Exercise, Workout
from app.schemas.workout import (
    ChatResponse,
    ExerciseBase,
    SuggestedExercise,
    SuggestionResponse,
    WorkoutCreate,
)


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


class TestGetWorkoutByDate:
    def test_no_workout(self, client):
        resp = client.get("/api/workouts/by-date/2025-01-15")
        assert resp.status_code == 200
        assert resp.json() is None

    def test_found(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15), raw_input="test")
        workout.exercises.append(Exercise(name="squat", sets=3, reps=5, weight=100.0))
        db_session.add(workout)
        db_session.commit()

        resp = client.get("/api/workouts/by-date/2025-01-15")
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == "2025-01-15"
        assert len(data["exercises"]) == 1

    def test_invalid_date_format(self, client):
        resp = client.get("/api/workouts/by-date/not-a-date")
        assert resp.status_code == 400


class TestCreateEmptyWorkout:
    def test_creates(self, client, db_session):
        resp = client.post("/api/workouts/create-empty?date_str=2025-03-01")
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == "2025-03-01"
        assert data["exercises"] == []

    def test_returns_existing(self, client, db_session):
        workout = Workout(date=date(2025, 3, 1))
        db_session.add(workout)
        db_session.commit()

        resp = client.post("/api/workouts/create-empty?date_str=2025-03-01")
        assert resp.status_code == 200
        assert resp.json()["id"] == workout.id

    def test_invalid_date(self, client):
        resp = client.post("/api/workouts/create-empty?date_str=bad")
        assert resp.status_code == 400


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

    @patch("app.api.routes.parse_workout")
    def test_parse_only_does_not_save(self, mock_parse, client):
        # /workouts/parse returns structured exercises for review WITHOUT persisting.
        mock_parse.return_value = WorkoutCreate(
            date=date(2025, 1, 15),
            exercises=[ExerciseBase(name="bench press", sets=4, reps=8, weight=70.0)],
        )
        resp = client.post("/api/workouts/parse", json={"text": "bench 4x8 70kg"})
        assert resp.status_code == 200
        assert resp.json()["exercises"][0]["name"] == "bench press"
        assert client.get("/api/workouts").json() == []  # nothing saved

    @patch("app.api.routes.parse_workout", side_effect=Exception("LLM down"))
    def test_parse_only_llm_failure_returns_502(self, mock_parse, client):
        assert client.post("/api/workouts/parse", json={"text": "x"}).status_code == 502


class TestAddExerciseToWorkout:
    def test_add(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15))
        db_session.add(workout)
        db_session.commit()

        resp = client.post(
            f"/api/workouts/{workout.id}/exercises",
            json={"name": "bench press", "sets": 4, "reps": 8, "weight": 80.0, "rpe": 8.0},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "bench press"
        assert data["sets"] == 4

    def test_workout_not_found(self, client):
        resp = client.post(
            "/api/workouts/999/exercises",
            json={"name": "squat", "sets": 3, "reps": 5, "weight": 100.0},
        )
        assert resp.status_code == 404


class TestUpdateExercise:
    def test_update(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15))
        exercise = Exercise(name="bench press", sets=4, reps=8, weight=80.0)
        workout.exercises.append(exercise)
        db_session.add(workout)
        db_session.commit()

        resp = client.put(
            f"/api/exercises/{exercise.id}",
            json={"weight": 85.0, "rpe": 9.0},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["weight"] == 85.0
        assert data["rpe"] == 9.0
        assert data["name"] == "bench press"  # unchanged

    def test_not_found(self, client):
        resp = client.put("/api/exercises/999", json={"weight": 100.0})
        assert resp.status_code == 404


class TestDeleteExercise:
    def test_delete(self, client, db_session):
        workout = Workout(date=date(2025, 1, 15))
        exercise = Exercise(name="bench press", sets=4, reps=8, weight=80.0)
        workout.exercises.append(exercise)
        db_session.add(workout)
        db_session.commit()
        eid = exercise.id

        resp = client.delete(f"/api/exercises/{eid}")
        assert resp.status_code == 200
        assert resp.json()["detail"] == "Exercise deleted"

        # Verify gone
        assert db_session.get(Exercise, eid) is None

    def test_not_found(self, client):
        resp = client.delete("/api/exercises/999")
        assert resp.status_code == 404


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


class TestChat:
    @patch("app.api.routes.chat_with_context")
    def test_success(self, mock_chat, client):
        mock_chat.return_value = ChatResponse(reply="Keep pushing! Your bench is improving.")
        resp = client.post(
            "/api/chat",
            json={"message": "How's my bench progress?", "history": []},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "bench" in data["reply"].lower()

    @patch("app.api.routes.chat_with_context", side_effect=Exception("LLM error"))
    def test_llm_failure_returns_502(self, mock_chat, client):
        resp = client.post("/api/chat", json={"message": "hello", "history": []})
        assert resp.status_code == 502


class TestSeedData:
    def test_seed(self, client, db_session):
        resp = client.post("/api/seed")
        assert resp.status_code == 200
        data = resp.json()
        assert "Seeded" in data["detail"]

        # Verify workouts were created
        workouts_resp = client.get("/api/workouts")
        assert len(workouts_resp.json()) > 0

        # Bodyweight moves must stay weightless (no phantom kg PR).
        bests = client.get("/api/exercises/bests").json()
        assert "pullups" not in bests and "tricep dips" not in bests

    def test_seed_idempotent(self, client, db_session):
        # First seed
        client.post("/api/seed")
        first_count = len(client.get("/api/workouts").json())

        # Second seed should not add more
        client.post("/api/seed")
        second_count = len(client.get("/api/workouts").json())
        assert first_count == second_count
