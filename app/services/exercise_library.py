"""A compact, opinionated exercise library powering the deterministic coach.

Each exercise knows which training "buckets" it belongs to (push / pull / legs /
upper / lower / full), what equipment it needs, and whether it's a primary compound
movement. The coach uses this to assemble a balanced, personalized session without
relying on an LLM — so the daily plan is always available, fast, and trustworthy.
"""

from __future__ import annotations

# Equipment tags the user can select during onboarding.
EQUIPMENT_OPTIONS = ["barbell", "dumbbell", "machine", "bodyweight", "kettlebell", "bands"]

GOALS = {
    "build_muscle": "Build muscle",
    "lose_fat": "Lose fat",
    "get_stronger": "Get stronger",
    "general_fitness": "General fitness",
}

EXPERIENCE_LEVELS = {
    "beginner": "Beginner (< 1 yr)",
    "intermediate": "Intermediate (1–3 yrs)",
    "advanced": "Advanced (3+ yrs)",
}

STYLES = {
    "full_body": "Full body",
    "upper_lower": "Upper / Lower",
    "push_pull_legs": "Push / Pull / Legs",
}

# Cycle order for each training style.
STYLE_CYCLES = {
    "full_body": ["full"],
    "upper_lower": ["upper", "lower"],
    "push_pull_legs": ["push", "pull", "legs"],
}


class Ex:
    __slots__ = ("name", "buckets", "equipment", "muscles", "compound", "hold")

    def __init__(self, name, buckets, equipment, muscles, compound, hold=False):
        self.name = name
        self.buckets = set(buckets)
        self.equipment = equipment
        self.muscles = muscles
        self.compound = compound
        self.hold = hold  # isometric — prescribed as a timed hold (seconds), not reps


# name, buckets, equipment, primary muscles, is_compound
_LIB: list[Ex] = [
    # --- Push ---
    Ex("bench press", ["push", "upper"], "barbell", ["chest", "triceps", "front delts"], True),
    Ex("incline dumbbell press", ["push", "upper"], "dumbbell", ["chest", "front delts"], True),
    Ex("overhead press", ["push", "upper"], "barbell", ["shoulders", "triceps"], True),
    Ex("dumbbell shoulder press", ["push", "upper"], "dumbbell", ["shoulders", "triceps"], True),
    Ex("push ups", ["push", "upper", "full"], "bodyweight", ["chest", "triceps"], True),
    Ex("tricep dips", ["push", "upper"], "bodyweight", ["triceps", "chest"], False),
    Ex("cable tricep pushdown", ["push", "upper"], "machine", ["triceps"], False),
    Ex("lateral raise", ["push", "upper"], "dumbbell", ["shoulders"], False),
    # --- Pull ---
    Ex("deadlift", ["pull", "lower", "full"], "barbell", ["back", "glutes", "hamstrings"], True),
    Ex("barbell row", ["pull", "upper"], "barbell", ["back", "biceps"], True),
    Ex("pullups", ["pull", "upper"], "bodyweight", ["back", "biceps"], True),
    Ex("lat pulldown", ["pull", "upper"], "machine", ["back", "biceps"], True),
    Ex("seated cable row", ["pull", "upper"], "machine", ["back", "biceps"], True),
    Ex("dumbbell row", ["pull", "upper"], "dumbbell", ["back", "biceps"], True),
    Ex("face pull", ["pull", "upper"], "machine", ["rear delts", "back"], False),
    Ex("barbell curl", ["pull", "upper"], "barbell", ["biceps"], False),
    Ex("dumbbell curl", ["pull", "upper"], "dumbbell", ["biceps"], False),
    # --- Legs ---
    Ex("squat", ["legs", "lower", "full"], "barbell", ["quads", "glutes"], True),
    Ex("front squat", ["legs", "lower"], "barbell", ["quads"], True),
    Ex("romanian deadlift", ["legs", "lower"], "barbell", ["hamstrings", "glutes"], True),
    Ex("leg press", ["legs", "lower"], "machine", ["quads", "glutes"], True),
    Ex("goblet squat", ["legs", "lower", "full"], "dumbbell", ["quads", "glutes"], True),
    Ex("walking lunge", ["legs", "lower", "full"], "dumbbell", ["quads", "glutes"], True),
    Ex("bodyweight squat", ["legs", "lower", "full"], "bodyweight", ["quads", "glutes"], True),
    Ex("leg curl", ["legs", "lower"], "machine", ["hamstrings"], False),
    Ex("calf raise", ["legs", "lower"], "machine", ["calves"], False),
    # --- Core / full ---
    Ex("plank", ["full", "lower", "upper"], "bodyweight", ["core"], False, hold=True),
    Ex("hanging leg raise", ["full", "upper"], "bodyweight", ["core"], False),
    Ex("kettlebell swing", ["full", "legs"], "kettlebell", ["glutes", "hamstrings", "back"], True),
]


# Rep schemes by goal: (compound_sets, compound_reps, accessory_sets, accessory_reps)
_SCHEME = {
    "get_stronger": (5, 5, 3, 8),
    "build_muscle": (4, 8, 3, 12),
    "lose_fat": (3, 15, 3, 15),
    "general_fitness": (3, 10, 3, 12),
}

# How many exercises per session by experience level.
_SESSION_SIZE = {"beginner": 4, "intermediate": 5, "advanced": 6}


_MUSCLE_INDEX = {e.name: e.muscles for e in _LIB}

# Muscles for which the 10–20 weekly-sets hypertrophy landmark is meaningful.
TRACKED_MUSCLES = ["chest", "back", "shoulders", "quads", "hamstrings", "glutes", "biceps", "triceps"]


def muscles_for(name: str) -> list[str]:
    """Primary muscles worked by an exercise name (best-effort via the library)."""
    return _MUSCLE_INDEX.get(name.strip().lower(), [])


_HOLD_INDEX = {e.name for e in _LIB if e.hold}
# Free-weight compounds (squat/bench/deadlift/OHP/rows…) — the lifts worth setting
# a PR goal on, distinct from machine compounds (leg press) and isolations.
_MAIN_LIFT_INDEX = {e.name for e in _LIB if e.compound and e.equipment in ("barbell", "dumbbell")}


def is_hold(name: str) -> bool:
    """True for isometric moves (plank, etc.) — prescribed as a timed hold, not reps."""
    return name.strip().lower() in _HOLD_INDEX


def is_main_lift(name: str) -> bool:
    """True for free-weight compound lifts — the natural anchors for strength goals."""
    return name.strip().lower() in _MAIN_LIFT_INDEX


def alternatives_for(name: str, equipment: list[str], limit: int = 4) -> list[str]:
    """Swap candidates: other available exercises that train the same primary
    muscle(s) — so a user can substitute a lift they can't or don't want to do.
    Ranked by muscle overlap, then matching compound/accessory role."""
    target = next((e for e in _LIB if e.name == name.strip().lower()), None)
    if target is None:
        return []
    tmuscles = set(target.muscles)
    scored = []
    for e in available_exercises(equipment):
        if e.name == target.name:
            continue
        overlap = len(set(e.muscles) & tmuscles)
        if overlap:
            scored.append((-overlap, e.compound != target.compound, e.name))
    scored.sort()  # most overlap first, same role first, then name
    return [n for *_, n in scored[:limit]]


def available_exercises(equipment: list[str]) -> list[Ex]:
    """Exercises the user can perform with their selected equipment.

    Bodyweight is always available as a fallback so a plan can never be empty.
    """
    allowed = set(equipment) | {"bodyweight"}
    return [e for e in _LIB if e.equipment in allowed]


def scheme_for(goal: str) -> tuple[int, int, int, int]:
    return _SCHEME.get(goal, _SCHEME["general_fitness"])


def session_size(experience: str) -> int:
    return _SESSION_SIZE.get(experience, 4)


def _order(items: list[Ex], prioritize: set[str], rotation: int) -> list[Ex]:
    """Prioritized items first (continuity); rotate the rest for session variety."""
    pri = [e for e in items if e.name in prioritize]
    rest = [e for e in items if e.name not in prioritize]
    if rest and rotation:
        r = rotation % len(rest)
        rest = rest[r:] + rest[:r]
    return pri + rest


def pick_exercises(
    bucket: str,
    equipment: list[str],
    experience: str,
    prioritize: set[str] | None = None,
    rotation: int = 0,
) -> list[Ex]:
    """Pick a balanced session for a bucket: compounds first, then accessories.

    `prioritize` (exercises you already train + goal-relevant lifts) is surfaced
    first within each group for continuity & goal focus; `rotation` rotates the
    remaining picks so consecutive same-day sessions aren't identical.
    """
    prioritize = prioritize or set()

    pool = [e for e in available_exercises(equipment) if bucket in e.buckets]
    compounds = _order([e for e in pool if e.compound], prioritize, rotation)
    accessories = _order([e for e in pool if not e.compound], prioritize, rotation)

    size = session_size(experience)
    n_compound = min(len(compounds), max(2, size - 2))
    chosen = compounds[:n_compound]
    remaining = size - len(chosen)
    chosen += accessories[:remaining]
    # If still short (sparse equipment), backfill with any remaining pool exercise.
    if len(chosen) < size:
        for e in pool:
            if e not in chosen:
                chosen.append(e)
            if len(chosen) >= size:
                break
    return chosen


# Goal keyword -> library exercises that build toward it (deterministic goal focus).
GOAL_FOCUS = {
    "pull-up": ["pullups", "lat pulldown"], "pull up": ["pullups", "lat pulldown"],
    "pullup": ["pullups", "lat pulldown"], "chin-up": ["pullups"], "chin up": ["pullups"],
    "muscle-up": ["pullups", "tricep dips"], "muscle up": ["pullups", "tricep dips"],
    "muscleup": ["pullups", "tricep dips"], "dip": ["tricep dips"],
    "l-sit": ["hanging leg raise", "plank"], "l sit": ["hanging leg raise", "plank"],
    "handstand": ["overhead press", "push ups"], "pistol": ["bodyweight squat", "goblet squat", "walking lunge"],
    "front lever": ["pullups", "barbell row"], "planche": ["push ups", "tricep dips"],
    "abs": ["plank", "hanging leg raise"], "core": ["plank", "hanging leg raise"],
    "bench": ["bench press", "incline dumbbell press"], "squat": ["squat", "front squat"],
    "deadlift": ["deadlift", "romanian deadlift"],
}


def goal_focus_exercises(titles: list[str]) -> set[str]:
    """Exercise names that move the user toward their active goals."""
    out: set[str] = set()
    for t in titles:
        tl = (t or "").lower()
        for kw, exs in GOAL_FOCUS.items():
            if kw in tl:
                out.update(exs)
    return out
