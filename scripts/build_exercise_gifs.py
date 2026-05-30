"""Build exercise demo GIFs + a how-to guide index from the Free Exercise DB.

Source: https://github.com/yuhonas/free-exercise-db (Unlicense / public domain).
For each CoGym library movement we pick the best-matching entry, download its two
demonstration frames, and stitch them into a small looping animated GIF. We also
emit app/static/exercises/index.json with instructions + muscles so the app can
show "how do I do this?" for every planned/logged exercise.

Run once (network needed):  uv run python scripts/build_exercise_gifs.py
"""

from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path

from PIL import Image

DB_JSON = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
IMG_BASE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
OUT = Path(__file__).parent.parent / "app" / "static" / "exercises"

# CoGym exercise -> ordered candidate dataset ids; first that exists wins.
# Fallback keyword search if none match.
MAP: dict[str, tuple[list[str], list[str]]] = {
    "bench press": (["Barbell_Bench_Press_-_Medium_Grip"], ["bench", "press"]),
    "incline dumbbell press": (["Incline_Dumbbell_Press"], ["incline", "dumbbell", "press"]),
    "overhead press": (["Standing_Military_Press", "Seated_Barbell_Military_Press"], ["military", "press"]),
    "dumbbell shoulder press": (["Seated_Dumbbell_Press", "Dumbbell_Shoulder_Press"], ["dumbbell", "shoulder", "press"]),
    "push ups": (["Pushups"], ["pushups"]),
    "tricep dips": (["Dips_-_Triceps_Version", "Bench_Dips"], ["dips"]),
    "cable tricep pushdown": (["Triceps_Pushdown", "Triceps_Pushdown_-_Rope_Attachment"], ["pushdown"]),
    "lateral raise": (["Side_Lateral_Raise", "Cable_Seated_Lateral_Raise", "Lateral_Raise_-_With_Bands"], ["lateral", "raise"]),
    "deadlift": (["Barbell_Deadlift"], ["deadlift"]),
    "barbell row": (["Bent_Over_Barbell_Row"], ["barbell", "row"]),
    "pullups": (["Pullups"], ["pullups"]),
    "lat pulldown": (["Wide-Grip_Lat_Pulldown", "Close-Grip_Front_Lat_Pulldown"], ["lat", "pulldown"]),
    "seated cable row": (["Seated_Cable_Rows"], ["seated", "cable", "row"]),
    "dumbbell row": (["One-Arm_Dumbbell_Row", "Bent_Over_Two-Dumbbell_Row"], ["dumbbell", "row"]),
    "face pull": (["Face_Pull"], ["face", "pull"]),
    "barbell curl": (["Barbell_Curl"], ["barbell", "curl"]),
    "dumbbell curl": (["Dumbbell_Bicep_Curl", "Dumbbell_Alternate_Bicep_Curl"], ["dumbbell", "curl"]),
    "squat": (["Barbell_Squat", "Barbell_Full_Squat"], ["squat"]),
    "front squat": (["Front_Barbell_Squat", "Front_Squat_Clean_Grip"], ["front", "squat"]),
    "romanian deadlift": (["Romanian_Deadlift"], ["romanian"]),
    "leg press": (["Leg_Press"], ["leg", "press"]),
    "goblet squat": (["Goblet_Squat"], ["goblet"]),
    "walking lunge": (["Bodyweight_Walking_Lunge", "Dumbbell_Lunges", "Barbell_Walking_Lunge"], ["lunge"]),
    "bodyweight squat": (["Bodyweight_Squat"], ["bodyweight", "squat"]),
    "leg curl": (["Lying_Leg_Curls", "Seated_Leg_Curl"], ["leg", "curl"]),
    "calf raise": (["Standing_Calf_Raises", "Rocking_Standing_Calf_Raise", "Calf_Raises_-_With_Bands"], ["calf", "raise"]),
    "plank": (["Plank"], ["plank"]),
    "hanging leg raise": (["Hanging_Leg_Raise"], ["hanging", "leg"]),
    "kettlebell swing": (["Two-Arm_Kettlebell_Swing", "One-Arm_Kettlebell_Swings"], ["kettlebell", "swing"]),
}


def slug(name: str) -> str:
    return name.replace(" ", "-")


def fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def fit(im: Image.Image, w: int = 400) -> Image.Image:
    im = im.convert("RGB")
    ratio = w / im.width
    return im.resize((w, int(im.height * ratio)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads(fetch_bytes(DB_JSON))
    by_id = {e["id"]: e for e in data}

    def resolve(candidates, keywords):
        for c in candidates:
            if c in by_id and len(by_id[c].get("images", [])) >= 2:
                return by_id[c]
        for e in data:
            n = e["name"].lower()
            if all(k in n for k in keywords) and len(e.get("images", [])) >= 2:
                return e
        return None

    index = {}
    misses = []
    for name, (cands, kw) in MAP.items():
        entry = resolve(cands, kw)
        if not entry:
            misses.append(name)
            continue
        frames = []
        for img_path in entry["images"][:2]:
            raw = fetch_bytes(IMG_BASE + img_path)
            frames.append(fit(Image.open(io.BytesIO(raw))))
        frames[1] = frames[1].resize(frames[0].size)
        gif_path = OUT / f"{slug(name)}.gif"
        frames[0].save(
            gif_path, save_all=True, append_images=[frames[1]],
            duration=[900, 900], loop=0, optimize=True, format="GIF",
        )
        index[name] = {
            "gif": f"/static/exercises/{slug(name)}.gif",
            "instructions": entry.get("instructions", []),
            "primary": entry.get("primaryMuscles", []),
            "secondary": entry.get("secondaryMuscles", []),
            "equipment": entry.get("equipment"),
            "source": entry["id"],
        }
        print(f"  ✓ {name:24s} -> {entry['id']}  ({gif_path.stat().st_size // 1024} KB)")

    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(f"\nBuilt {len(index)} exercise GIFs. Misses: {misses or 'none'}")
    total = sum(f.stat().st_size for f in OUT.glob('*.gif'))
    print(f"Total GIF size: {total // 1024} KB")


if __name__ == "__main__":
    main()
