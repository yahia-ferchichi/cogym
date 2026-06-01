"""Tests for the coach foundation: profiles, analytics, achievements, plan engine."""

from datetime import date, timedelta

from app.db.models import Exercise, Workout
from app.services import achievements, analytics, coach_service, profile_service


def _add_workout(db, d: date, exercises: list[tuple]):
    """exercises: list of (name, sets, reps, weight, rpe)."""
    from app.services.metrics_engine import compute_and_store_metrics

    w = Workout(date=d, raw_input="test")
    for name, sets, reps, weight, rpe in exercises:
        w.exercises.append(Exercise(name=name, sets=sets, reps=reps, weight=weight, rpe=rpe))
    db.add(w)
    db.flush()
    compute_and_store_metrics(db, w.exercises, d)
    db.commit()
    return w


# --- Profile -----------------------------------------------------------------


class TestProfile:
    def test_get_creates_default(self, client):
        resp = client.get("/api/profile")
        assert resp.status_code == 200
        data = resp.json()
        assert data["onboarded"] is False
        assert data["equipment"] == ["bodyweight"]

    def test_onboard_marks_onboarded(self, client):
        resp = client.post(
            "/api/profile/onboard",
            json={"name": "Sam", "goal": "get_stronger", "equipment": ["barbell"]},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["onboarded"] is True
        assert data["name"] == "Sam"
        assert data["goal"] == "get_stronger"
        assert data["equipment"] == ["barbell"]

    def test_update_profile(self, client):
        client.post("/api/profile/onboard", json={"name": "A"})
        resp = client.put("/api/profile", json={"training_frequency": 5, "units": "lb"})
        assert resp.status_code == 200
        assert resp.json()["training_frequency"] == 5
        assert resp.json()["units"] == "lb"

    def test_premium_toggle(self, client):
        assert client.post("/api/profile/premium", json={"is_premium": True}).json()["is_premium"]
        assert not client.post("/api/profile/premium", json={"is_premium": False}).json()[
            "is_premium"
        ]

    def test_equipment_roundtrip(self, db_session):
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(db_session, p, {"equipment": ["barbell", "machine"]})
        assert profile_service.equipment_list(p) == ["barbell", "machine"]


# --- Analytics ---------------------------------------------------------------


class TestAnalytics:
    def test_streak_counts_consecutive_days(self, db_session):
        today = date.today()
        for i in range(3):
            _add_workout(db_session, today - timedelta(days=i), [("squat", 3, 5, 100, 8)])
        assert analytics.current_streak(db_session, today) == 3

    def test_streak_breaks_on_gap(self, db_session):
        today = date.today()
        _add_workout(db_session, today, [("squat", 3, 5, 100, 8)])
        _add_workout(db_session, today - timedelta(days=2), [("squat", 3, 5, 100, 8)])
        assert analytics.current_streak(db_session, today) == 1

    def test_streak_zero_when_stale(self, db_session):
        old = date.today() - timedelta(days=10)
        _add_workout(db_session, old, [("squat", 3, 5, 100, 8)])
        assert analytics.current_streak(db_session, date.today()) == 0

    def test_streak_grace_counts_yesterday_across_month_boundary(self, db_session):
        # Trained through the last day of May but not yet on June 1: the streak holds
        # (one-day grace) and date math is calendar-correct across the month edge.
        for d in (date(2026, 5, 30), date(2026, 5, 31)):
            _add_workout(db_session, d, [("squat", 3, 5, 100, 8)])
        assert analytics.current_streak(db_session, date(2026, 6, 1)) == 2  # not 0

    def test_longest_streak_spans_month_boundary(self, db_session):
        for d in (date(2026, 5, 30), date(2026, 5, 31), date(2026, 6, 1)):
            _add_workout(db_session, d, [("squat", 3, 5, 100, 8)])
        assert analytics.longest_streak(db_session) == 3

    def test_weekly_sessions_and_volume(self, db_session):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        _add_workout(db_session, monday, [("bench press", 4, 10, 50, 8)])  # 2000
        assert analytics.sessions_in_week(db_session, today) == 1
        assert analytics.volume_in_week(db_session, today) == 2000.0

    def test_pr_detection_in_week(self, db_session):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        _add_workout(db_session, monday, [("deadlift", 1, 5, 140, 9)])
        assert "deadlift" in analytics.prs_in_week(db_session, today)

    def test_last_set_lookup(self, db_session):
        today = date.today()
        _add_workout(db_session, today - timedelta(days=3), [("squat", 3, 5, 90, 7)])
        _add_workout(db_session, today, [("squat", 3, 5, 100, 8)])
        last = analytics.last_set_for_exercise(db_session, "squat")
        assert last.weight == 100


# --- Achievements ------------------------------------------------------------


class TestAchievements:
    def test_first_workout_unlocks(self, db_session):
        p = profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        new = achievements.check_achievements(db_session, p)
        db_session.commit()
        keys = {a.key for a in new}
        assert "first_workout" in keys

    def test_no_duplicate_unlocks(self, db_session):
        p = profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        achievements.check_achievements(db_session, p)
        db_session.commit()
        second = achievements.check_achievements(db_session, p)
        db_session.commit()
        assert all(a.key != "first_workout" for a in second)

    def test_first_pr_requires_a_measurable_lift(self, db_session):
        p = profile_service.get_or_create(db_session)
        # Bodyweight-only sessions set no measurable (e1RM) PR → "New PR!" stays locked.
        _add_workout(db_session, date.today() - timedelta(days=2), [("pullups", 3, 8, 0, 7)])
        _add_workout(db_session, date.today() - timedelta(days=1), [("pullups", 3, 9, 0, 7)])
        achievements.check_achievements(db_session, p)
        db_session.commit()
        assert "first_pr" not in achievements.unlocked_keys(db_session)
        # A weighted lift records a real e1RM → unlocks.
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        achievements.check_achievements(db_session, p)
        db_session.commit()
        assert "first_pr" in achievements.unlocked_keys(db_session)

    def test_all_definitions_endpoint(self, client):
        resp = client.get("/api/achievements/all")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 15
        assert all("unlocked" in d for d in data)

    def test_body_logged_achievement_unlocks(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/body", json={"weight_kg": 80})
        titles = {a["title"] for a in client.get("/api/achievements").json()}
        assert "Tracking It" in titles

    def test_routine_saved_achievement_unlocks(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/routines", json={"name": "A", "exercises": [{"name": "squat", "sets": 3, "reps": 5}]})
        titles = {a["title"] for a in client.get("/api/achievements").json()}
        assert "The Architect" in titles


# --- Coach plan & insights ---------------------------------------------------


class TestCoach:
    def test_today_plan_for_fresh_user(self, db_session):
        profile_service.get_or_create(db_session)
        plan = coach_service.get_today_plan(db_session)
        assert plan.exercises  # a fresh, non-fatigued user gets a plan
        assert plan.readiness == "fresh"

    def test_already_trained_today(self, db_session):
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        plan = coach_service.get_today_plan(db_session)
        assert plan.already_trained is True
        assert plan.focus == "Done"

    def test_fatigued_user_gets_rest(self, db_session):
        profile_service.get_or_create(db_session)
        today = date.today()
        # 3 days trained in last 3 days, but not today -> fatigued rest recommendation
        for i in range(1, 4):
            _add_workout(db_session, today - timedelta(days=i), [("squat", 3, 5, 100, 8)])
        plan = coach_service.get_today_plan(db_session)
        assert plan.readiness == "fatigued"
        assert plan.exercises == []

    def test_fatigued_user_can_force_a_light_session(self, db_session):
        # Autonomy: opting to train while fatigued yields a real (lighter) session,
        # not a dead end — fewer sets than fresh, and an honest recovery framing.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"preferred_style": "full_body", "equipment": ["barbell"]}
        )
        today = date.today()
        for i in range(1, 4):
            _add_workout(db_session, today - timedelta(days=i), [("squat", 3, 5, 100, 8)])
        fresh_sets = coach_service.get_today_plan(db_session).exercises  # rest card → []
        assert fresh_sets == []
        light = coach_service.get_today_plan(db_session, force_train=True)
        assert light.exercises, "force_train must produce a session"
        assert "light" in light.focus.lower() or "light" in light.subtitle.lower()
        # every exercise is trimmed vs the standard scheme (compound 4 → 3)
        from app.services import exercise_library
        c_sets = exercise_library.scheme_for(p.goal)[0]
        assert all(e.sets <= c_sets - 1 for e in light.exercises if not e.is_hold)

    def test_progressive_overload_bumps_easy_sets(self, db_session):
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(
            db_session, p, {"preferred_style": "full_body", "equipment": ["barbell"]}
        )
        # Last squat felt easy (RPE 6) a few days ago -> coach should suggest more load
        _add_workout(db_session, date.today() - timedelta(days=3), [("squat", 3, 5, 100, 6)])
        plan = coach_service.get_today_plan(db_session)
        squat = next((e for e in plan.exercises if e.name == "squat"), None)
        assert squat is not None
        assert squat.target_weight > 100

    def test_plan_notes_are_unit_free(self, db_session):
        # Notes must not bake in "kg"/"lb" — the target weight is shown separately in
        # the user's units, so a literal unit in the note reads wrong for lb users.
        from app.services.coach_service import _progressive_target
        _add_workout(db_session, date.today() - timedelta(days=4), [("bench press", 3, 5, 100, 6)])
        for kwargs in ({}, {"deload": True}, {"plateau": True}, {"fatigued": True}):
            fatigued = kwargs.pop("fatigued", False)
            _, note = _progressive_target(db_session, "bench press", fatigued, **kwargs)
            low = (note or "").lower()
            assert "kg" not in low and "lb" not in low, f"unit leaked into note: {note!r}"

    def test_insights_endpoint(self, client):
        client.post("/api/profile/onboard", json={"training_frequency": 3})
        resp = client.get("/api/coach/insights")
        assert resp.status_code == 200
        assert resp.json()["weekly_goal"] == 3

    def test_weekly_review_celebrates_goal_and_prs(self, db_session):
        # Goal-met + fresh-PR branches of the weekly-review narrative.
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(db_session, p, {"training_frequency": 1})
        monday = date.today() - timedelta(days=date.today().weekday())
        _add_workout(db_session, monday, [("bench press", 3, 5, 80, 8)])
        rv = coach_service.get_insights(db_session).weekly_review.lower()
        assert "hit your goal" in rv          # weekly goal met
        assert "personal record" in rv         # first-ever bench = a PR this week

    def test_logging_twice_same_day_merges_into_one_workout(self, client):
        # Re-logging (double-tap, or a second session) must not spawn duplicate
        # workouts that inflate total_workouts and clutter the recent list.
        client.post("/api/profile/onboard", json={})
        client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "bench press", "sets": [{"reps": 8, "weight": 60}]}]})
        client.post("/api/coach/log-session", json={"exercises": [
            {"name": "squat", "sets": 3, "reps": 5, "weight": 100}]})
        today = date.today().isoformat()
        todays = [w for w in client.get("/api/workouts").json() if w["date"] == today]
        assert len(todays) == 1  # merged, not duplicated
        names = {e["name"] for e in todays[0]["exercises"]}
        assert {"bench press", "squat"} <= names
        assert client.get("/api/coach/insights").json()["total_workouts"] == 1
        # The second log must NOT recompute metrics for the first lift (one row/date).
        assert len(client.get("/api/metrics/bench press").json()) == 1

    def test_today_endpoint(self, client):
        client.post("/api/profile/onboard", json={"preferred_style": "push_pull_legs"})
        resp = client.get("/api/coach/today")
        assert resp.status_code == 200
        assert "focus" in resp.json()

    def test_suggest_goal_from_top_lift(self, db_session):
        profile_service.get_or_create(db_session)
        # No lifts yet → nothing to anchor a suggestion to.
        assert coach_service.suggest_goal(db_session) is None
        _add_workout(db_session, date.today(), [("deadlift", 3, 5, 120, 8)])
        s = coach_service.suggest_goal(db_session)
        assert s and "deadlift" in s["title"].lower() and s["kind"] == "strength"
        # Suggested target is a stretch above the current best e1RM (~140kg).
        import re
        tgt = int(re.search(r"(\d+)", s["title"]).group(1))
        assert tgt > 120

    def test_suggest_goal_prefers_compound_over_machine(self, db_session):
        # Leg press has a higher e1RM, but the goal should anchor to the compound.
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("leg press", 4, 8, 200, 8), ("deadlift", 3, 5, 120, 8)])
        s = coach_service.suggest_goal(db_session)
        assert s and "deadlift" in s["title"].lower()

    def test_suggest_goal_rep_stretch_for_bodyweight(self, db_session):
        # Calisthenics athlete (no weighted lift) gets a rep-stretch suggestion.
        profile_service.get_or_create(db_session)
        from app.db.models import Exercise, ExerciseSet, Workout
        from app.services.metrics_engine import compute_and_store_metrics
        w = Workout(date=date.today(), raw_input="t")
        ex = Exercise(name="pullups", sets=3, reps=12, weight=0)
        for i in range(1, 4):
            ex.set_details.append(ExerciseSet(set_number=i, reps=12 - i, weight=0))
        w.exercises.append(ex)
        db_session.add(w)
        db_session.flush()
        compute_and_store_metrics(db_session, [ex], date.today())
        db_session.commit()
        s = coach_service.suggest_goal(db_session)
        assert s and "pullups" in s["title"].lower() and "rep" in s["title"].lower()
        assert s["kind"] == "skill"

    def test_suggest_goal_exceeds_a_completed_goal(self, db_session):
        # Completing a goal must not re-suggest the same target — the next one is higher.
        from app.db.models import Goal
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("deadlift", 3, 5, 120, 8)])
        db_session.add(Goal(title="Deadlift 150 kg", kind="strength", done=True))
        db_session.commit()
        s = coach_service.suggest_goal(db_session)
        import re
        assert s and "deadlift" in s["title"].lower()
        assert int(re.search(r"(\d+)", s["title"]).group(1)) > 150  # above the completed goal

    def test_suggest_goal_skips_when_already_targeted(self, db_session):
        from app.db.models import Goal
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("deadlift", 3, 5, 120, 8)])
        db_session.add(Goal(title="Deadlift 200 kg", kind="strength"))
        db_session.commit()
        assert coach_service.suggest_goal(db_session) is None  # already chasing deadlift

    def test_rep_bests_endpoint(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "pullups", "sets": [{"reps": 8, "weight": 0}, {"reps": 12, "weight": 0}]}]})
        best = client.get("/api/exercises/rep-bests").json()
        assert best.get("pullups") == 12  # max single-set reps

    def test_alternatives_endpoint_respects_equipment(self, client):
        # HTTP wiring: alternatives come from the profile's equipment, exclude self.
        client.post("/api/profile/onboard", json={"equipment": ["bodyweight"]})
        alts = client.get("/api/exercises/alternatives/bench%20press").json()["alternatives"]
        assert "bench press" not in alts
        assert "barbell row" not in alts  # no barbell when bodyweight-only
        assert all(isinstance(a, str) for a in alts)
        # Unknown lift → empty list, still 200.
        assert client.get("/api/exercises/alternatives/zzz%20unknown").json()["alternatives"] == []

    def test_today_train_param_overrides_rest(self, client):
        # Route param train=1 turns a fatigue rest-recommendation into a light session.
        client.post("/api/profile/onboard", json={"preferred_style": "full_body", "equipment": ["barbell"]})
        today = date.today()
        for i in range(1, 4):  # trained the last 3 days → fatigued
            d = (today - timedelta(days=i)).isoformat()
            client.post(f"/api/workouts/create-empty?date_str={d}")
            w = client.get(f"/api/workouts/by-date/{d}").json()
            client.post(f"/api/workouts/{w['id']}/exercises",
                        json={"name": "squat", "sets": 4, "reps": 5, "weight": 100})
        rest = client.get("/api/coach/today").json()
        assert rest["readiness"] == "fatigued" and rest["exercises"] == []
        light = client.get("/api/coach/today?train=1").json()
        assert light["exercises"] and "light" in light["focus"].lower()

    def test_routines_crud(self, client):
        assert client.get("/api/routines").json() == []
        r = client.post("/api/routines", json={"name": "Push A", "exercises": [
            {"name": "bench press", "sets": 4, "reps": 8},
            {"name": "overhead press", "sets": 3, "reps": 10},
        ]}).json()
        assert r["name"] == "Push A"
        assert len(r["exercises"]) == 2
        listed = client.get("/api/routines").json()
        assert len(listed) == 1 and listed[0]["exercises"][0]["name"] == "bench press"
        assert client.delete(f"/api/routines/{r['id']}").status_code == 200
        assert client.get("/api/routines").json() == []

    def test_goals_crud(self, client):
        assert client.get("/api/goals").json() == []
        g = client.post("/api/goals", json={"title": "First muscle-up", "kind": "skill"}).json()
        assert g["title"] == "First muscle-up" and g["done"] is False
        client.post("/api/goals", json={"title": "Bench bodyweight", "kind": "strength"})
        assert len(client.get("/api/goals").json()) == 2
        upd = client.put(f"/api/goals/{g['id']}", json={"done": True}).json()
        assert upd["done"] is True
        assert client.delete(f"/api/goals/{g['id']}").status_code == 200
        assert len(client.get("/api/goals").json()) == 1

    def test_coach_state_in_chat_context(self, db_session):
        from app.services.llm_service import _coach_state
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        state = _coach_state(db_session)
        assert "sessions this week" in state.lower()
        assert "training block" in state.lower()  # periodization phase fed to the chat coach

    def test_coach_state_includes_plateau(self, db_session):
        # The chat coach must know about a detected plateau so it can advise on it.
        from app.services.llm_service import _coach_state
        profile_service.get_or_create(db_session)
        today = date.today()
        for i, wt in enumerate([100, 102, 101, 100, 101]):
            _add_workout(db_session, today - timedelta(days=(5 - i) * 4), [("bench press", 3, 5, wt, 8)])
        assert "plateau" in _coach_state(db_session).lower()

    def test_goals_feed_ai_context(self, db_session):
        from app.db.models import Goal
        from app.services import profile_service
        from app.services.llm_service import _profile_summary
        profile_service.get_or_create(db_session)
        db_session.add(Goal(title="L-sit", kind="skill"))
        db_session.commit()
        summary = _profile_summary(db_session)
        assert "L-sit" in summary

    def test_week_streak_counts_weeks_hitting_goal(self, db_session):
        from app.services import coach_service
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(db_session, p, {"training_frequency": 2})
        today = date.today()
        # This week + previous two weeks each hit the 2-session goal.
        for wk in range(3):
            base = today - timedelta(days=7 * wk)
            monday = base - timedelta(days=base.weekday())
            _add_workout(db_session, monday, [("squat", 3, 5, 100, 8)])
            _add_workout(db_session, monday + timedelta(days=2), [("bench press", 3, 5, 60, 8)])
        ins = coach_service.get_insights(db_session)
        assert ins.week_streak == 3
        assert ins.longest_week_streak == 3

    def test_week_streak_forgives_one_rest_week(self, db_session):
        from app.services import analytics
        p = profile_service.get_or_create(db_session)
        profile_service.apply_update(db_session, p, {"training_frequency": 1})
        today = date.today()
        # Weeks 0 and 2 hit goal; week 1 is a rest week (missed) -> grace keeps streak.
        for wk in (0, 2, 3):
            base = today - timedelta(days=7 * wk)
            monday = base - timedelta(days=base.weekday())
            _add_workout(db_session, monday + timedelta(days=1), [("squat", 3, 5, 100, 8)])
        ws = analytics.week_streak(db_session, 1, today)
        assert ws["week_streak"] >= 3
        assert ws["week_streak_grace_used"] is True

    def test_identity_line_present(self, db_session):
        from app.services import coach_service
        profile_service.get_or_create(db_session)
        _add_workout(db_session, date.today(), [("squat", 3, 5, 100, 8)])
        ins = coach_service.get_insights(db_session)
        assert "vote" in ins.identity_line.lower()
        assert ins.identity_votes == 1
        assert ins.streak_message

    def test_volume_landmarks(self, client):
        client.post("/api/profile/onboard", json={"training_frequency": 3})
        client.post("/api/seed")
        resp = client.get("/api/coach/volume")
        assert resp.status_code == 200
        data = resp.json()
        assert data["optimal_low"] == 10 and data["optimal_high"] == 20
        assert len(data["muscles"]) >= 6
        assert all(m["status"] in ("under", "optimal", "high") for m in data["muscles"])

    def test_share_card_is_png(self, client):
        client.post("/api/profile/onboard", json={"name": "Yahia", "training_frequency": 4})
        client.post("/api/seed")
        resp = client.get("/api/share/card.png")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"  # PNG magic bytes

    def test_share_card_trio_never_repeats_hero(self):
        # The supporting stats must not show the same streak as the big hero number.
        from types import SimpleNamespace

        from app.services.share_card import _hero, _stat_trio
        cases = [
            SimpleNamespace(week_streak=2, current_streak=3, longest_streak=5, total_workouts=12),
            SimpleNamespace(week_streak=0, current_streak=3, longest_streak=3, total_workouts=8),
            SimpleNamespace(week_streak=0, current_streak=0, longest_streak=0, total_workouts=4),
        ]
        for ins in cases:
            _, hero_label = _hero(ins)
            labels = [lab for _, lab in _stat_trio(ins, None, False)]
            assert hero_label not in labels
            assert len(labels) == len(set(labels))  # no internal dupes either

    def test_share_card_headlines_a_fresh_pr(self):
        from types import SimpleNamespace

        from app.services.share_card import _hero, _stat_trio
        ins = SimpleNamespace(week_streak=2, current_streak=3, longest_streak=5, total_workouts=20)
        pr = ("deadlift", "140kg")
        big, label = _hero(ins, pr)
        assert big == "140kg" and "DEADLIFT" in label and "PR" in label
        # The PR'd lift isn't repeated as the "top lift" in the trio.
        labels = [lab for _, lab in _stat_trio(ins, ("deadlift", 140.0), False, pr)]
        assert "DEADLIFT" not in labels and label not in labels

    def test_bodyweight_log_and_list(self, client):
        assert client.post("/api/body", json={"weight_kg": 80.5}).status_code == 200
        data = client.get("/api/body").json()
        assert len(data) == 1
        assert data[0]["weight_kg"] == 80.5

    def test_bodyweight_upsert_same_day(self, client):
        client.post("/api/body", json={"weight_kg": 80.0})
        client.post("/api/body", json={"weight_kg": 79.5})
        data = client.get("/api/body").json()
        assert len(data) == 1  # upserted, not appended
        assert data[0]["weight_kg"] == 79.5

    def test_bodyweight_latest(self, client):
        assert client.get("/api/body/latest").json() is None
        client.post("/api/body", json={"weight_kg": 77.0})
        assert client.get("/api/body/latest").json()["weight_kg"] == 77.0

    def test_delete_workout(self, client):
        client.post("/api/profile/onboard", json={})
        w = client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "bench press", "sets": [{"reps": 5, "weight": 100}]},
        ]}).json()
        assert len(client.get("/api/workouts").json()) == 1
        assert client.get("/api/metrics/bench press").json()  # metric exists
        resp = client.delete(f"/api/workouts/{w['id']}")
        assert resp.status_code == 200
        assert client.get("/api/workouts").json() == []
        assert client.get("/api/metrics/bench press").json() == []  # stale metric cleaned
        assert client.delete(f"/api/workouts/{w['id']}").status_code == 404

    def test_log_session_records_edited_workout(self, client):
        client.post("/api/profile/onboard", json={"equipment": ["barbell"]})
        resp = client.post(
            "/api/coach/log-session",
            json={"exercises": [
                {"name": "Bench Press", "sets": 4, "reps": 8, "weight": 70, "rpe": 8},
                {"name": "squat", "sets": 5, "reps": 5, "weight": 100},
            ]},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["exercises"]) == 2
        assert data["date"] == date.today().isoformat()
        # names normalized to lowercase; appears as today's workout
        names = {e["name"] for e in data["exercises"]}
        assert "bench press" in names
        # metrics computed for the session
        assert client.get("/api/metrics/bench press").json()

    def test_log_detailed_per_set(self, client):
        client.post("/api/profile/onboard", json={})
        resp = client.post(
            "/api/coach/log-detailed",
            json={"exercises": [{"name": "Bench Press", "sets": [
                {"reps": 8, "weight": 80, "rpe": 8},
                {"reps": 7, "weight": 80, "rpe": 9},
                {"reps": 5, "weight": 85, "rpe": 9.5},
            ]}]},
        )
        assert resp.status_code == 200
        ex = resp.json()["exercises"][0]
        assert ex["sets"] == 3
        assert len(ex["set_details"]) == 3
        assert ex["set_details"][0]["reps"] == 8
        # exact volume = 8*80 + 7*80 + 5*85 = 1625
        metric = client.get("/api/metrics/bench press").json()[0]
        assert metric["total_volume"] == 1625.0

    def test_log_detailed_skips_empty_sets(self, client):
        client.post("/api/profile/onboard", json={})
        resp = client.post(
            "/api/coach/log-detailed",
            json={"exercises": [{"name": "squat", "sets": [{"reps": 5, "weight": 100}, {"reps": 0, "weight": 0}]}]},
        )
        assert len(resp.json()["exercises"][0]["set_details"]) == 1

    def test_export_csv(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "bench press", "sets": [{"reps": 8, "weight": 80, "rpe": 8}, {"reps": 7, "weight": 80}]},
        ]})
        resp = client.get("/api/export.csv")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert "attachment" in resp.headers.get("content-disposition", "")
        lines = resp.text.strip().splitlines()
        assert lines[0] == "date,exercise,sets,set_number,reps,weight_kg,rpe"
        assert any("bench press" in row for row in lines[1:])
        assert len([r for r in lines[1:] if "bench press" in r]) == 2  # one row per set

    def test_best_set_reps_for_bodyweight(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "pullups", "sets": [{"reps": 8, "weight": 0}, {"reps": 12, "weight": 0}, {"reps": 6, "weight": 0}]},
        ]})
        bs = client.get("/api/exercises/best-set/pullups").json()
        assert bs["reps"] == 12 and bs["weight"] == 0  # best set = most reps for bodyweight
        assert client.get("/api/exercises/best-set/unknownlift").json() is None

    def test_exercise_bests_endpoint(self, client):
        client.post("/api/profile/onboard", json={})
        client.post("/api/coach/log-detailed", json={"exercises": [
            {"name": "deadlift", "sets": [{"reps": 5, "weight": 140}]},
        ]})
        bests = client.get("/api/exercises/bests").json()
        assert "deadlift" in bests
        assert bests["deadlift"] > 140  # e1RM > top weight

    def test_last_performance_endpoint(self, client):
        client.post("/api/profile/onboard", json={})
        client.post(
            "/api/coach/log-session",
            json={"exercises": [{"name": "bench press", "sets": 4, "reps": 8, "weight": 80, "rpe": 8}]},
        )
        resp = client.post("/api/exercises/last", json={"names": ["bench press", "squat"]})
        assert resp.status_code == 200
        data = resp.json()
        assert data["bench press"]["weight"] == 80
        assert data["bench press"]["reps"] == 8
        assert data["squat"] is None

    def test_log_session_empty_is_allowed(self, client):
        client.post("/api/profile/onboard", json={})
        resp = client.post("/api/coach/log-session", json={"exercises": []})
        assert resp.status_code == 200
        assert resp.json()["exercises"] == []

    def test_accept_plan_creates_workout(self, client):
        client.post("/api/profile/onboard", json={"equipment": ["barbell", "dumbbell"]})
        resp = client.post("/api/coach/accept-plan")
        assert resp.status_code == 200
        assert len(resp.json()["exercises"]) > 0
        # It should appear as today's workout
        today = date.today().isoformat()
        by_date = client.get(f"/api/workouts/by-date/{today}").json()
        assert by_date is not None
