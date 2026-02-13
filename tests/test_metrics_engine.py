from datetime import date

from app.db.models import ComputedMetric, Exercise
from app.services.metrics_engine import (
    compute_and_store_metrics,
    compute_e1rm,
    compute_fatigue_score,
    compute_total_volume,
)


class TestComputeTotalVolume:
    def test_basic(self):
        assert compute_total_volume(4, 8, 80) == 2560

    def test_single_set(self):
        assert compute_total_volume(1, 1, 100) == 100

    def test_zero_weight(self):
        assert compute_total_volume(3, 10, 0) == 0


class TestComputeE1RM:
    def test_epley_formula(self):
        # weight * (1 + reps / 30)
        result = compute_e1rm(80, 8)
        assert round(result, 2) == 101.33

    def test_single_rep(self):
        result = compute_e1rm(100, 1)
        assert round(result, 2) == 103.33

    def test_zero_reps_returns_zero(self):
        assert compute_e1rm(100, 0) == 0.0

    def test_zero_weight_returns_zero(self):
        assert compute_e1rm(0, 10) == 0.0


class TestComputeFatigueScore:
    def test_no_data_returns_none(self, db_session):
        result = compute_fatigue_score(db_session, "bench press")
        assert result is None

    def test_single_entry(self, db_session):
        db_session.add(
            ComputedMetric(
                exercise_name="bench press",
                date=date(2025, 1, 1),
                total_volume=2400.0,
            )
        )
        db_session.flush()
        result = compute_fatigue_score(db_session, "bench press")
        assert result == 2400.0

    def test_averages_last_five(self, db_session):
        for i in range(7):
            db_session.add(
                ComputedMetric(
                    exercise_name="squat",
                    date=date(2025, 1, i + 1),
                    total_volume=1000.0 + i * 100,
                )
            )
        db_session.flush()
        # Last 5 by date desc: 1600, 1500, 1400, 1300, 1200 → mean = 1400
        result = compute_fatigue_score(db_session, "squat")
        assert result == 1400.0

    def test_ignores_other_exercises(self, db_session):
        db_session.add(
            ComputedMetric(
                exercise_name="deadlift",
                date=date(2025, 1, 1),
                total_volume=5000.0,
            )
        )
        db_session.flush()
        result = compute_fatigue_score(db_session, "bench press")
        assert result is None


class TestComputeAndStoreMetrics:
    def test_stores_metrics(self, db_session):
        exercises = [
            Exercise(name="bench press", sets=4, reps=8, weight=80.0),
            Exercise(name="squat", sets=3, reps=5, weight=120.0),
        ]
        # Need to associate with a workout for the ORM
        from app.db.models import Workout

        workout = Workout(date=date(2025, 1, 15), raw_input="test")
        for ex in exercises:
            workout.exercises.append(ex)
        db_session.add(workout)
        db_session.flush()

        metrics = compute_and_store_metrics(db_session, workout.exercises, date(2025, 1, 15))

        assert len(metrics) == 2

        bench_metric = metrics[0]
        assert bench_metric.exercise_name == "bench press"
        assert bench_metric.total_volume == 2560.0
        assert bench_metric.estimated_1rm == 101.33

        squat_metric = metrics[1]
        assert squat_metric.exercise_name == "squat"
        assert squat_metric.total_volume == 1800.0
        assert squat_metric.estimated_1rm == 140.0
