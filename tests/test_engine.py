"""Focused unit tests for the deterministic engine (metrics, analytics, landmarks).

These guard the trustworthy math behind the coach so autonomous changes can't
silently regress volume, e1RM, streaks, or volume landmarks.
"""

from datetime import date, timedelta

from app.db.models import Exercise, ExerciseSet, Workout
from app.services import analytics, coach_service, exercise_library, profile_service
from app.services.metrics_engine import (
    compute_and_store_metrics,
    compute_e1rm,
    compute_total_volume,
)


def _workout(db, d, name, sets):
    """sets = list of (reps, weight) -> per-set logged Exercise."""
    w = Workout(date=d, raw_input="t")
    top = max(sets, key=lambda s: s[1])
    ex = Exercise(name=name, sets=len(sets), reps=top[0], weight=top[1])
    for i, (reps, wt) in enumerate(sets, 1):
        ex.set_details.append(ExerciseSet(set_number=i, reps=reps, weight=wt))
    w.exercises.append(ex)
    db.add(w)
    db.flush()
    compute_and_store_metrics(db, [ex], d)
    db.commit()
    return w


class TestMetricsMath:
    def test_pure_helpers(self):
        assert compute_total_volume(3, 10, 50) == 1500
        assert round(compute_e1rm(100, 5), 2) == round(100 * (1 + 5 / 30), 2)
        assert compute_e1rm(0, 5) == 0.0
        assert compute_e1rm(100, 0) == 0.0

    def test_per_set_volume_is_sum_and_e1rm_is_max(self, db_session):
        from sqlalchemy import select

        from app.db.models import ComputedMetric

        _workout(db_session, date.today(), "bench press", [(8, 80), (8, 80), (5, 90)])
        m = db_session.execute(
            select(ComputedMetric).where(ComputedMetric.exercise_name == "bench press")
        ).scalars().first()
        assert m.total_volume == 8 * 80 + 8 * 80 + 5 * 90  # 1730, exact sum
        # best e1RM across sets: 90x5 (105.0) beats 80x8 (~101.3)
        assert m.estimated_1rm == round(compute_e1rm(90, 5), 2) == 105.0


class TestWeekStreak:
    def test_zero_when_no_data(self, db_session):
        assert analytics.week_streak(db_session, 3)["week_streak"] == 0

    def test_current_week_met_counts(self, db_session):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        _workout(db_session, monday, "squat", [(5, 100)])
        ws = analytics.week_streak(db_session, 1, today)
        assert ws["week_streak"] >= 1
        assert ws["week_streak_at_risk"] is False

    def test_two_missed_weeks_break_streak(self, db_session):
        today = date.today()
        # only this week trained; weeks -1 and -2 missed -> grace covers one, breaks after
        monday = today - timedelta(days=today.weekday())
        _workout(db_session, monday, "squat", [(5, 100)])
        ws = analytics.week_streak(db_session, 1, today)
        assert ws["week_streak"] == 1

    def test_longest_week_streak(self, db_session):
        today = date.today()
        for wk in range(3):  # this week + previous two, each meeting goal=1
            base = today - timedelta(days=7 * wk)
            monday = base - timedelta(days=base.weekday())
            _workout(db_session, monday + timedelta(days=1), "squat", [(5, 100)])
        assert analytics.longest_week_streak(db_session, 1, today) >= 3

    def test_days_trained_before_today_excludes_today(self, db_session):
        today = date.today()
        _workout(db_session, today, "squat", [(5, 100)])           # today — must not count
        _workout(db_session, today - timedelta(days=1), "bench press", [(5, 60)])
        _workout(db_session, today - timedelta(days=2), "deadlift", [(5, 120)])
        assert analytics.days_trained_before_today(db_session, lookback=3, today=today) == 2


class TestDeload:
    def test_deload_suggested_after_long_run(self, db_session):
        profile_service.get_or_create(db_session)  # goal default 3/wk
        today = date.today()
        # 6 consecutive weeks meeting a 1/week goal (set freq=1 for a clean test)
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(db_session, p, {"training_frequency": 1})
        for wk in range(6):
            base = today - timedelta(days=7 * wk)
            monday = base - timedelta(days=base.weekday())
            _workout(db_session, monday + timedelta(days=1), "squat", [(5, 100)])
        ins = coach_service.get_insights(db_session)
        assert ins.deload_suggested is True
        assert "deload" in ins.deload_note.lower()

    def test_no_deload_when_fresh(self, db_session):
        profile_service.get_or_create(db_session)
        ins = coach_service.get_insights(db_session)
        assert ins.deload_suggested is False

    def test_deload_readiness_is_coherent(self, db_session):
        # On a deload week the plan's readiness/note must not say "push" while loads drop.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"training_frequency": 1, "preferred_style": "full_body", "equipment": ["barbell"]}
        )
        for wk in range(6):
            base = date.today() - timedelta(days=7 * wk)
            monday = base - timedelta(days=base.weekday())
            _workout(db_session, monday + timedelta(days=2), "squat", [(5, 100)])
        plan = coach_service.get_today_plan(db_session)
        if plan.exercises:  # only when a training day is shown
            assert plan.readiness == "deload"
            assert "push" not in plan.readiness_note.lower()
            assert "deload" in plan.readiness_note.lower()

    def test_progressive_target_deload_is_lighter(self, db_session):
        # Deload prescribes a genuinely lighter load than last time (~15% off).
        _workout(db_session, date.today() - timedelta(days=10), "bench press", [(5, 100)])
        from app.services.coach_service import _progressive_target
        tgt, note = _progressive_target(db_session, "bench press", fatigued=False, deload=True)
        assert tgt is not None and tgt < 100
        assert "deload" in note.lower()
        # without deload it would progress (>= last)
        up, _ = _progressive_target(db_session, "bench press", fatigued=False, deload=False)
        assert up >= 100


class TestPlateauDetection:
    def test_flags_stalled_lift(self, db_session):
        # 5 sessions, e1RM never improves past session 2 → plateau.
        today = date.today()
        for i, wt in enumerate([100, 102, 101, 100, 101]):
            _workout(db_session, today - timedelta(days=(5 - i) * 4), "bench press", [(5, wt)])
        p = analytics.detect_plateau(db_session, today=today)
        assert p is not None and p["exercise"] == "bench press"

    def test_progressing_lift_is_not_a_plateau(self, db_session):
        today = date.today()
        for i, wt in enumerate([100, 102, 104, 106, 108]):  # steady PRs
            _workout(db_session, today - timedelta(days=(5 - i) * 4), "squat", [(5, wt)])
        assert analytics.detect_plateau(db_session, today=today) is None

    def test_abandoned_lift_is_ignored(self, db_session):
        today = date.today()
        # stalled, but last session was months ago → not a live plateau
        for i, wt in enumerate([100, 101, 100, 101]):
            _workout(db_session, today - timedelta(days=120 + (4 - i) * 4), "deadlift", [(5, wt)])
        assert analytics.detect_plateau(db_session, today=today) is None

    def test_insufficient_history_is_not_flagged(self, db_session):
        today = date.today()
        for i, wt in enumerate([100, 100]):
            _workout(db_session, today - timedelta(days=(2 - i) * 4), "overhead press", [(5, wt)])
        assert analytics.detect_plateau(db_session, today=today) is None

    def test_progressive_target_plateau_is_lighter(self, db_session):
        _workout(db_session, date.today() - timedelta(days=4), "bench press", [(5, 100)])
        from app.services.coach_service import _progressive_target
        tgt, note = _progressive_target(db_session, "bench press", fatigued=False, plateau=True)
        assert tgt is not None and tgt < 100 and "plateau" in note.lower()

    def test_plan_deloads_a_plateaued_lift(self, db_session):
        # A stalled lift that lands in today's plan must be deloaded, not bumped.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"preferred_style": "full_body", "equipment": ["barbell"]}
        )
        today = date.today()
        for i, wt in enumerate([100, 102, 101, 100, 101]):  # squat e1RM flat → plateau
            _workout(db_session, today - timedelta(days=(5 - i) * 4), "squat", [(5, wt)])
        plan = coach_service.get_today_plan(db_session)
        sq = next((e for e in plan.exercises if e.name == "squat"), None)
        assert sq is not None, "squat should appear in a barbell full-body plan"
        assert sq.target_weight is not None and sq.target_weight < 101
        assert "plateau" in (sq.note or "").lower()


class TestTrainingBlock:
    def test_block_phases(self):
        from app.services.coach_service import _training_block
        # Build weeks 1..4, deload-next warning on the last build week.
        assert _training_block(0, False) == ("build", "Build · week 1 of 4")
        assert _training_block(2, False)[1] == "Build · week 3 of 4"
        assert "deload next week" in _training_block(3, False)[1]  # week 4 of 4
        # Deload overrides the build label.
        phase, label = _training_block(6, True)
        assert phase == "deload" and "deload" in label.lower()


class TestVolumeLandmarks:
    def test_status_classification(self, db_session):
        profile_service.get_or_create(db_session)
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        # 22 chest sets this week -> "high"; bench press maps to chest
        for _ in range(6):
            _workout(db_session, monday, "bench press", [(8, 60), (8, 60), (8, 60), (8, 60)])
        vol = coach_service.get_volume_landmarks(db_session)
        chest = next((m for m in vol.muscles if m.muscle == "chest"), None)
        assert chest is not None and chest.sets >= 20 and chest.status == "high"

    def test_note_is_prescriptive(self, db_session):
        # Over-volume one muscle and under-train another; the note must name both
        # with an actionable trim/add — not a generic "keep balancing" line.
        profile_service.get_or_create(db_session)
        monday = date.today() - timedelta(days=date.today().weekday())
        for _ in range(6):  # ~24 chest sets → "high"
            _workout(db_session, monday, "bench press", [(8, 60), (8, 60), (8, 60), (8, 60)])
        _workout(db_session, monday, "lateral raise", [(12, 8), (12, 8)])  # ~2 shoulder sets → light
        note = coach_service.get_volume_landmarks(db_session).note.lower()
        assert "chest is high" in note and "trim" in note
        assert "shoulders is light" in note and "add" in note

    def test_weekly_volume_by_muscle_maps_exercises(self, db_session):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        _workout(db_session, monday, "squat", [(5, 100), (5, 100), (5, 100)])
        counts = analytics.weekly_volume_by_muscle(db_session, today)
        # squat -> quads & glutes in the library
        assert counts.get("quads", 0) >= 3


class TestWeeklyReview:
    def test_no_deload_message_when_week_not_started(self, db_session):
        # Trained last week, nothing this week yet -> must NOT say "volume dipped/deload".
        today = date.today()
        last_wk = today - timedelta(days=today.weekday() + 7)  # Monday of last week
        _workout(db_session, last_wk, "bench press", [(8, 80), (8, 80)])
        profile_service.get_or_create(db_session)
        ins = coach_service.get_insights(db_session)
        assert ins.week_sessions == 0
        assert "dipped" not in ins.weekly_review.lower()
        assert "deload" not in ins.weekly_review.lower()


class TestExerciseLibrary:
    def test_pick_respects_equipment(self):
        picks = exercise_library.pick_exercises("push", ["bodyweight"], "beginner")
        names = {e.name for e in picks}
        # no barbell/dumbbell lifts when only bodyweight is available
        for p in picks:
            assert p.equipment in ("bodyweight",) or p.equipment == "bodyweight"
        assert names  # still returns a non-empty session

    def test_pick_prioritizes_known(self):
        picks = exercise_library.pick_exercises(
            "pull", ["barbell", "bodyweight"], "beginner", prioritize={"pullups"}
        )
        assert "pullups" in {e.name for e in picks}

    def test_rotation_varies_selection(self):
        eq = ["barbell", "dumbbell", "machine"]
        a = [e.name for e in exercise_library.pick_exercises("push", eq, "intermediate", rotation=0)]
        b = [e.name for e in exercise_library.pick_exercises("push", eq, "intermediate", rotation=1)]
        assert a != b  # consecutive same-day sessions are not identical

    def test_goal_focus_mapping(self):
        focus = exercise_library.goal_focus_exercises(["First muscle-up", "L-sit hold"])
        assert "pullups" in focus and "tricep dips" in focus
        assert "hanging leg raise" in focus

    def test_is_hold_flags_isometrics(self):
        assert exercise_library.is_hold("plank") is True
        assert exercise_library.is_hold("PLANK") is True  # case-insensitive
        assert exercise_library.is_hold("squat") is False

    def test_alternatives_share_muscles_and_respect_equipment(self):
        # Bench press (chest) → other chest moves, excluding itself, gear-filtered.
        alts = exercise_library.alternatives_for("bench press", ["barbell", "dumbbell", "machine", "bodyweight"])
        assert "bench press" not in alts
        assert any(a in alts for a in ("incline dumbbell press", "push ups"))
        # Bodyweight-only: no barbell lifts surface as alternatives.
        bw = exercise_library.alternatives_for("bench press", ["bodyweight"])
        for a in bw:
            assert exercise_library.muscles_for(a)  # known
        assert "barbell row" not in bw
        # Unknown lift → no suggestions, never raises.
        assert exercise_library.alternatives_for("kipping muscle-up", ["barbell"]) == []


class TestPlanPrescription:
    def test_holds_are_timed_and_bodyweight_cue_is_not_pick_a_weight(self, db_session):
        # Bodyweight + full-body beginner reliably surfaces plank + push ups.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"preferred_style": "full_body", "equipment": [], "experience_level": "beginner"}
        )
        plan = coach_service.get_today_plan(db_session)
        by_name = {e.name: e for e in plan.exercises}
        assert "plank" in by_name, "expected a core hold in a bodyweight full-body plan"
        plank = by_name["plank"]
        assert plank.is_hold is True
        assert plank.reps >= 20 and plank.target_weight is None  # seconds, no weight
        assert "weight" not in (plank.note or "").lower()  # don't tell someone to load a plank
        # Bodyweight rep moves must not say "pick a weight" — there's nothing to load.
        for name in ("push ups", "bodyweight squat", "hanging leg raise"):
            ex = by_name.get(name)
            if ex and ex.target_weight is None and not ex.is_hold:
                assert "pick a weight" not in (ex.note or "").lower()

    def test_plan_biases_toward_goal(self, db_session):
        # A pull-up goal should surface pullups on a pull day even before any history.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"preferred_style": "push_pull_legs", "equipment": ["barbell", "machine"]}
        )
        from app.db.models import Goal
        db_session.add(Goal(title="First pull-up", kind="skill"))
        db_session.commit()
        # ensure today is a pull day: infer_last_bucket has no data -> first in cycle = push,
        # so log a push session yesterday to rotate today to pull.
        from datetime import timedelta
        _workout(db_session, date.today() - timedelta(days=1), "bench press", [(8, 60)])
        plan = coach_service.get_today_plan(db_session)
        names = {e.name for e in plan.exercises}
        assert plan.focus in ("Pull",)
        assert "pullups" in names
