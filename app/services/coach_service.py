"""The coach — turns history + profile into "what should I do today?" and a
progress narrative. Deterministic by design so it's always available and never
hallucinates. The LLM is used only for optional flavor in chat/suggestions.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.db.models import UserProfile
from app.schemas.workout import (
    CoachInsights,
    Milestone,
    MuscleVolume,
    PlannedExercise,
    TodayPlan,
    VolumeLandmarks,
)
from app.services import analytics, exercise_library, profile_service

_BUCKET_LABELS = {
    "push": "Push",
    "pull": "Pull",
    "legs": "Legs",
    "upper": "Upper Body",
    "lower": "Lower Body",
    "full": "Full Body",
}


def _infer_last_bucket(db: Session, cycle: list[str]) -> str | None:
    """Look at the most recent workout and guess which bucket it was."""
    workout = analytics.last_workout(db)
    if not workout or not workout.exercises:
        return None
    counts = {b: 0 for b in cycle}
    for ex in workout.exercises:
        groups = exercise_library.available_exercises(exercise_library.EQUIPMENT_OPTIONS)
        for lib_ex in groups:
            if lib_ex.name == ex.name.strip().lower():
                for b in lib_ex.buckets:
                    if b in counts:
                        counts[b] += 1
    if not any(counts.values()):
        return None
    return max(counts, key=counts.get)


def _next_bucket(db: Session, style: str) -> str:
    cycle = exercise_library.STYLE_CYCLES.get(style, ["full"])
    if len(cycle) == 1:
        return cycle[0]
    last = _infer_last_bucket(db, cycle)
    if last is None or last not in cycle:
        return cycle[0]
    idx = (cycle.index(last) + 1) % len(cycle)
    return cycle[idx]


def _progressive_target(
    db: Session, name: str, fatigued: bool, deload: bool = False, plateau: bool = False
) -> tuple[float | None, str | None]:
    """Suggest a load for an exercise based on the user's last performance.

    Honest progressive overload: nudge up when the last set felt easy, hold or
    back off when hard/fatigued, prescribe a genuinely lighter load on a deload
    week, and — when a lift has stalled — drop ~10% to break the plateau instead
    of repeating the same load the user can't push past.
    """
    last = analytics.last_set_for_exercise(db, name)
    if last is None or last.weight <= 0:
        return None, "Pick a weight you can control for all reps"
    w = last.weight
    rpe = last.rpe
    # Notes stay unit-free of absolute weights — the exact target (shown beside the
    # scheme) is already formatted in the user's units, so baking "kg" in here would
    # read wrong for lb users. Keep the *rationale*, drop the hardcoded numbers.
    if deload:
        light = round((w * 0.85) / 2.5) * 2.5  # ~15% lighter, rounded to 2.5kg
        return max(light, 0.0), "Deload — ~15% lighter than last time, crisp & easy"
    if plateau:
        light = round((w * 0.90) / 2.5) * 2.5  # ~10% lighter to break the stall, then rebuild
        return max(light, 0.0), "Plateau breaker — drop ~10% and rebuild with crisp, fast reps"
    if fatigued:
        return round(w, 1), "Hold last weight — recover, don't grind"
    if rpe is not None and rpe <= 7:
        bump = 5.0 if w >= 60 else 2.5
        return round(w + bump, 1), f"Last set felt easy (RPE {rpe:g}) — go up a notch"
    if rpe is not None and rpe >= 9:
        return round(w, 1), f"Last set was tough (RPE {rpe:g}) — repeat that weight"
    return round(w + 2.5, 1), "Small jump from last time — keep the reps clean"


def _readiness(db: Session, today: date) -> tuple[str, str]:
    # Look at the three days *before* today — three in a row signals accumulated fatigue.
    recent = analytics.days_trained_before_today(db, lookback=3, today=today)
    if recent >= 3:
        return "fatigued", "You've trained 3 days straight. Consider a lighter session or rest."
    if recent == 2:
        return "ready", "Two sessions in — you're warmed into the week. Solid day to train."
    return "fresh", "Fresh and recovered. Great day to push a little."


def get_today_plan(db: Session, force_train: bool = False) -> TodayPlan:
    profile = profile_service.get_or_create(db)
    today = date.today()
    equipment = profile_service.equipment_list(profile)

    already = analytics.trained_today(db, today)
    readiness, readiness_note = _readiness(db, today)
    name = profile.name.strip()
    hi = f"Welcome back, {name}!" if name else "Welcome back!"

    if already:
        return TodayPlan(
            headline=f"{hi} Today's session is in the books.",
            focus="Done",
            subtitle="Nice work logging today. Recover well — protein, sleep, hydration.",
            readiness="rest",
            readiness_note="You've already trained today. Add more sets if you've got gas in the tank.",
            already_trained=True,
            exercises=[],
        )

    # Fatigued → recommend rest, but preserve autonomy: if the user says they feel
    # good (force_train), give them a genuinely *lighter* session rather than a
    # hard stop. "The plan suggests; you decide."
    if readiness == "fatigued" and not force_train:
        return TodayPlan(
            headline=f"{hi} Recovery is where you grow.",
            focus="Rest / Recovery",
            subtitle="You've trained hard recently. A rest day (or light mobility) is the smart move.",
            readiness=readiness,
            readiness_note=readiness_note,
            already_trained=False,
            exercises=[],
        )

    bucket = _next_bucket(db, profile.preferred_style)
    label = _BUCKET_LABELS.get(bucket, "Full Body")
    known = analytics.logged_exercise_names(db)
    goal_focus = exercise_library.goal_focus_exercises(analytics.active_goal_titles(db))
    rotation = analytics.total_workouts(db)  # advances each session → varied selection
    chosen = exercise_library.pick_exercises(
        bucket, equipment, profile.experience_level, prioritize=known | goal_focus, rotation=rotation
    )
    c_sets, c_reps, a_sets, a_reps = exercise_library.scheme_for(profile.goal)
    fatigued = readiness == "fatigued"
    # Deload week: after 5+ consecutive goal-meeting weeks, prescribe lighter loads
    # so the plan matches the recovery advice (and trim a set off accessories).
    deload = analytics.week_streak(db, max(1, profile.training_frequency))["week_streak"] >= 5
    # Opted-in training on a fatigued day: keep it deliberately light & short.
    fatigued_light = fatigued and force_train
    light = deload or fatigued_light
    if deload:
        # Keep the hero coherent with the deload plan — don't say "push" while deloading.
        readiness = "deload"
        readiness_note = "Deload week — keep loads light & crisp. Recovery now is what drives your next PR."
    elif fatigued_light:
        readiness_note = "You're still recovering — this is a light session. Keep loads easy and stop if anything feels off."

    # Close the plateau loop: if a lift has stalled, deload *that lift* in the plan
    # instead of prescribing a +load the user already can't hit (matches the banner).
    plateau = analytics.detect_plateau(db)
    plateau_name = plateau["exercise"] if plateau else None

    planned: list[PlannedExercise] = []
    for ex in chosen:
        sets, reps = (c_sets, c_reps) if ex.compound else (a_sets, a_reps)
        if light:
            sets = max(2, sets - 1)
        is_stalled = plateau_name is not None and ex.name == plateau_name and not deload
        target, note = _progressive_target(db, ex.name, fatigued, deload=deload, plateau=is_stalled)
        is_hold = ex.hold
        if is_hold:
            # Isometric: prescribe a timed hold (seconds), never a weight or "reps".
            reps = 30
            target = None
            note = "Hold with a braced core — add 5s when it feels easy."
        elif target is None and ex.equipment == "bodyweight":
            # No external load to pick — progress bodyweight moves by adding reps.
            note = "Bodyweight — own every rep through full range; add a rep when all sets feel strong."
        planned.append(
            PlannedExercise(
                name=ex.name, sets=sets, reps=reps, target_weight=target, note=note, is_hold=is_hold
            )
        )

    goal_label = exercise_library.GOALS.get(profile.goal, "your goals")
    if deload:
        load_note = "🪫 deload week — lighter loads"
    elif fatigued_light:
        load_note = "😌 light recovery session"
    else:
        load_note = "progressive overload applied"
    headline = (
        f"{hi} Light {label} session — recovery mode."
        if fatigued_light else f"{hi} Today is {label} day."
    )
    return TodayPlan(
        headline=headline,
        focus=f"Light {label}" if fatigued_light else label,
        subtitle=f"Built for {goal_label.lower()} • {len(planned)} exercises • {load_note}.",
        readiness=readiness,
        readiness_note=readiness_note,
        already_trained=False,
        exercises=planned,
    )


def _build_milestone(db: Session, profile: UserProfile) -> Milestone | None:
    total = analytics.total_workouts(db)
    for target in (1, 10, 25, 50, 100, 200):
        if total < target:
            return Milestone(label="Workouts logged", current=total, target=target)
    return None


def _weekly_review(
    db: Session, week_sessions: int, weekly_goal: int, trend: float | None, prs: list[str]
) -> str:
    bits = []
    if week_sessions >= weekly_goal and weekly_goal > 0:
        bits.append(f"You hit your goal of {weekly_goal} sessions this week — that's the habit working. 🔥")
    elif week_sessions == 0:
        bits.append("No sessions logged this week yet. One workout is all it takes to start the momentum.")
    else:
        remaining = max(0, weekly_goal - week_sessions)
        bits.append(f"{week_sessions} of {weekly_goal} sessions done — {remaining} to go to hit your weekly goal.")
    # Only compare volume once there's current-week data — a not-yet-trained week
    # is naturally "down" and shouldn't trigger discouraging/deload messaging.
    if trend is not None and week_sessions > 0:
        if trend > 5:
            bits.append(f"Training volume is up {trend:g}% vs last week — you're progressing.")
        elif trend < -10:
            bits.append(f"Volume dipped {abs(trend):g}% vs last week — a deload week can be a good thing.")
    if prs:
        names = ", ".join(p.title() for p in prs[:3])
        bits.append(f"New personal record(s) this week: {names}. 💪")
    return " ".join(bits)


def _identity_line(total: int, freq: int) -> str:
    """Identity-based-habit reinforcement: each session is a vote (Atomic Habits)."""
    if total <= 0:
        return "Your first session is your first vote for becoming someone who trains."
    return f"Vote #{total} toward becoming someone who trains {max(1, freq)}× a week. 🗳️"


def _streak_message(ws: dict, longest_week: int) -> str:
    n = ws["week_streak"]
    if ws["week_streak_at_risk"]:
        need = ws["weekly_goal"] - ws["week_sessions"]
        s = "s" if need != 1 else ""
        return f"🔥 {n}-week streak — {need} more session{s} this week keeps it alive."
    if n >= 1:
        base = f"🔥 {n}-week streak — consistency is compounding."
        if ws["week_streak_grace_used"]:
            base += " 🛡️ A rest week was protected."
        return base
    if longest_week > 0:
        return f"Your best run: {longest_week} weeks. Hit your goal this week to start a fresh one. 💪"
    return "Hit your weekly goal to start a streak. The habit starts with one week."


_BLOCK_LEN = 4  # weeks of progressive build before a planned deload (4 build + 1 deload)


def _training_block(week_streak: int, deload: bool) -> tuple[str, str]:
    """Frame the open-ended streak as a periodized training block (mesocycle):
    4 build weeks → a deload week. Pure view over the existing week-streak; gives
    the user a structured 'Week 3 of 4, deload next' narrative instead of a number.
    Returns (phase, label)."""
    if deload:
        return "deload", "Deload week — recover to grow"
    wk = min(max(week_streak, 0), _BLOCK_LEN - 1) + 1  # 1..BLOCK_LEN
    tail = " — deload next week" if wk >= _BLOCK_LEN else ""
    return "build", f"Build · week {wk} of {_BLOCK_LEN}{tail}"


def get_insights(db: Session) -> CoachInsights:
    profile = profile_service.get_or_create(db)
    weekly_goal = max(1, profile.training_frequency)
    week_sessions = analytics.sessions_in_week(db)
    trend = analytics.volume_trend_pct(db)
    prs = analytics.prs_in_week(db)
    total = analytics.total_workouts(db)
    ws = analytics.week_streak(db, weekly_goal)
    longest_week = analytics.longest_week_streak(db, weekly_goal)
    # Deload science: after ~5+ consecutive goal-meeting weeks, a lighter week aids
    # recovery and supercompensation. Honest, non-pushy guidance.
    deload = ws["week_streak"] >= 5
    deload_note = (
        f"🪫 {ws['week_streak']} weeks of consistent training — consider a deload this week "
        "(≈10–20% lighter, or fewer sets). Recovery is when the gains lock in."
        if deload else ""
    )
    # Plateau detection: flag a still-trained lift that's stopped progressing and
    # give an evidence-based way out (unit-free so it reads right in kg or lb).
    plateau = analytics.detect_plateau(db)
    plateau_exercise = plateau["exercise"] if plateau else ""
    plateau_note = (
        f"📉 {plateau_exercise.title()} hasn't set a new best in 3 sessions. "
        "Break the stall: drop ~10% next session and build back up, earn an extra rep "
        "before adding load, or swap a close variation for 2–3 weeks."
        if plateau else ""
    )
    block_phase, block_label = _training_block(ws["week_streak"], deload)
    return CoachInsights(
        current_streak=analytics.current_streak(db),
        longest_streak=analytics.longest_streak(db),
        week_sessions=week_sessions,
        weekly_goal=weekly_goal,
        week_volume=round(analytics.volume_in_week(db), 1),
        volume_trend_pct=trend,
        total_workouts=total,
        prs_this_week=prs,
        next_milestone=_build_milestone(db, profile),
        weekly_review=_weekly_review(db, week_sessions, weekly_goal, trend, prs),
        week_streak=ws["week_streak"],
        week_streak_at_risk=ws["week_streak_at_risk"],
        week_streak_grace_used=ws["week_streak_grace_used"],
        longest_week_streak=longest_week,
        identity_votes=total,
        identity_line=_identity_line(total, profile.training_frequency),
        streak_message=_streak_message(ws, longest_week),
        deload_suggested=deload,
        deload_note=deload_note,
        plateau_exercise=plateau_exercise,
        plateau_note=plateau_note,
        block_phase=block_phase,
        block_label=block_label,
    )


def suggest_goal(db: Session) -> dict | None:
    """Suggest ONE concrete stretch goal from the user's strongest lift — if they
    don't already have a goal for it and aren't already goal-rich. Turns passive
    'add a goal' into a personalized prompt (goal-setting is a retention lever)."""
    import re

    from sqlalchemy import func, select

    from app.db.models import ComputedMetric, Exercise, ExerciseSet, Goal

    profile = profile_service.get_or_create(db)
    all_goal_titles = [t.lower() for t in db.execute(select(Goal.title)).scalars().all()]
    active = [t.lower() for t in analytics.active_goal_titles(db)]
    if len(active) >= 3:  # don't nag people who already set goals
        return None

    def _prior_target(lift: str) -> float:
        """Highest numeric target the user has ever set for this lift (active OR
        done) — so a completed goal isn't re-suggested at the same number."""
        best = 0.0
        for t in all_goal_titles:
            if lift in t:
                m = re.search(r"(\d+(?:\.\d+)?)", t)
                if m:
                    best = max(best, float(m.group(1)))
        return best
    # Weighted lift → a load stretch goal from the strongest lift.
    rows = db.execute(
        select(ComputedMetric.exercise_name, func.max(ComputedMetric.estimated_1rm)).group_by(
            ComputedMetric.exercise_name
        )
    ).all()
    bests = [(n, e) for n, e in rows if e and e > 0]
    if bests:
        # Anchor to the strongest free-weight main lift (squat/bench/deadlift…) —
        # a goal worth chasing — over a machine that may have a higher raw e1RM.
        mains = [b for b in bests if exercise_library.is_main_lift(b[0])]
        name, e1 = max(mains or bests, key=lambda x: x[1])
        if not any(name in t for t in active):
            lb = (profile.units or "kg") == "lb"
            cur = e1 * 2.2046226 if lb else e1
            step = 5
            target = int((cur + step) // step) * step + step  # next clean increment, a real stretch
            target = max(target, int(_prior_target(name)) + step)  # always above any prior goal
            return {"title": f"{name.title()} {target} {'lb' if lb else 'kg'}", "kind": "strength"}
    # Bodyweight athlete (no weighted lift, or it's already a goal) → a rep stretch.
    rep_rows = db.execute(
        select(Exercise.name, func.max(ExerciseSet.reps))
        .join(ExerciseSet, ExerciseSet.exercise_id == Exercise.id)
        .where(ExerciseSet.weight == 0)
        .group_by(Exercise.name)
    ).all()
    if not rep_rows:  # fall back to the summary row when there's no per-set detail
        rep_rows = db.execute(
            select(Exercise.name, func.max(Exercise.reps)).where(Exercise.weight == 0).group_by(Exercise.name)
        ).all()
    reps_cands = [(n, r) for n, r in rep_rows if r and r >= 5]  # a move they're already strong at
    if reps_cands:
        name, reps = max(reps_cands, key=lambda x: x[1])
        if not any(name in t for t in active):
            return {"title": f"{name.title()} {int(reps) + 3} reps", "kind": "skill"}
    return None


def get_volume_landmarks(db: Session) -> VolumeLandmarks:
    """Weekly sets per muscle vs the ~10–20 set hypertrophy landmark (SDT competence)."""
    counts = analytics.weekly_volume_by_muscle(db)
    muscles: list[MuscleVolume] = []
    optimal = 0
    for muscle in exercise_library.TRACKED_MUSCLES:
        sets = counts.get(muscle, 0)
        if sets < 10:
            status = "under"
        elif sets <= 20:
            status = "optimal"
            optimal += 1
        else:
            status = "high"
        muscles.append(MuscleVolume(muscle=muscle, sets=sets, status=status))
    muscles.sort(key=lambda m: m.sets, reverse=True)
    trained = sum(1 for m in muscles if m.sets > 0)
    if trained == 0:
        note = "Log this week's sessions to see your weekly volume per muscle."
    else:
        # Be prescriptive, not just descriptive: name the muscle that's over the
        # productive range (trim) and the trained-but-light one (add) so the chart
        # tells the user what to actually change — not just where they stand.
        parts = []
        if optimal:
            parts.append(f"{optimal} group{'s' if optimal != 1 else ''} in the 10–20 set sweet spot.")
        over = [m for m in muscles if m.status == "high"]  # sorted desc → first is highest
        if over:
            parts.append(f"{over[0].muscle.title()} is high ({over[0].sets} sets) — trim toward 20 to keep it productive.")
        light = [m for m in muscles if 0 < m.sets < 10]
        if light:
            low = min(light, key=lambda m: m.sets)
            parts.append(f"{low.muscle.title()} is light ({low.sets} set{'s' if low.sets != 1 else ''}) — add 1–2 sets to balance.")
        note = " ".join(parts) or "Build toward 10–20 working sets per muscle each week for the best growth stimulus."
    return VolumeLandmarks(muscles=muscles, note=note)
