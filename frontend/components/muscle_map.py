"""Exercise → muscle group mapping for heatmap and distribution charts."""

MUSCLE_MAP: dict[str, list[str]] = {
    "bench press": ["chest", "triceps", "front delts"],
    "squat": ["quads", "glutes", "hamstrings"],
    "deadlift": ["back", "glutes", "hamstrings"],
    "overhead press": ["shoulders", "triceps"],
    "barbell row": ["back", "biceps"],
    "pullups": ["back", "biceps"],
    "tricep dips": ["triceps", "chest"],
    "romanian deadlift": ["hamstrings", "glutes", "back"],
    "leg press": ["quads", "glutes"],
}

ALL_MUSCLE_GROUPS = [
    "chest",
    "back",
    "shoulders",
    "front delts",
    "quads",
    "hamstrings",
    "glutes",
    "biceps",
    "triceps",
]


def get_muscle_groups(exercise_name: str) -> list[str]:
    """Return muscle groups for an exercise, with fuzzy lowercase matching."""
    name = exercise_name.strip().lower()
    return MUSCLE_MAP.get(name, [])
