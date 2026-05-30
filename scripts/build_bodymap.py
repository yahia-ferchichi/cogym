"""Bake an anatomical muscle-map asset from react-body-highlighter (MIT).

Source: https://github.com/giavinh79/react-body-highlighter (src/assets/index.ts).
Parses the anterior/posterior muscle polygons into app/static/bodymap.json:
  { "front": [{"muscle": <our-key>, "polys": ["x y x y ...", ...]}], "back": [...],
    "viewBox": "minx miny w h" }
Our-key maps the library's anatomical slug to CoGym's Explore muscle filters.
"""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

INDEX = "https://raw.githubusercontent.com/giavinh79/react-body-highlighter/master/src/assets/index.ts"
META = "https://raw.githubusercontent.com/giavinh79/react-body-highlighter/master/src/component/metadata.ts"
OUT = Path(__file__).parent.parent / "app" / "static" / "bodymap.json"

# library slug -> CoGym Explore muscle key (must match MUSCLE_SYN keys); None = inert
SLUG_MAP = {
    "chest": "chest", "biceps": "biceps", "triceps": "triceps",
    "abs": "core", "obliques": "core",
    "front-deltoids": "shoulders", "back-deltoids": "shoulders", "trapezius": "back",
    "upper-back": "back", "lower-back": "back",
    "quadriceps": "quads", "hamstring": "hamstrings", "gluteal": "glutes",
    "calves": "calves", "left-soleus": "calves", "right-soleus": "calves",
    "adductor": "quads", "abductors": "glutes",
    "forearm": None, "head": None, "neck": None, "knees": None,
}


def fetch(u):
    return urllib.request.urlopen(u, timeout=30).read().decode()


def enum_map(meta_src):
    out = {}
    for name, slug in re.findall(r"(\w+):\s*'([^']+)'", meta_src):
        out[name] = slug
    return out


def parse_section(src, var, enum):
    """Parse `export const <var>: ISVGModelData[] = [ ... ];` into [(slug, [polys])]."""
    start = src.index(f"export const {var}")
    chunk = src[start:]
    out = []
    # each entry: muscle: MuscleType.X, svgPoints: [ '...', '...' ]
    for m in re.finditer(r"muscle:\s*MuscleType\.(\w+),\s*svgPoints:\s*\[(.*?)\]", chunk, re.S):
        ename, body = m.group(1), m.group(2)
        slug = enum.get(ename, ename.lower())
        polys = [p.strip() for p in re.findall(r"'([^']+)'", body)]
        out.append((slug, polys))
        # stop if we ran into the next export
        if "export const" in chunk[m.end():m.end() + 30]:
            break
    return out


def bounds(sections):
    xs, ys = [], []
    for _, _, polys in sections:
        for p in polys:
            nums = [float(n) for n in p.split()]
            xs += nums[0::2]
            ys += nums[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def main():
    idx = fetch(INDEX)
    enum = enum_map(fetch(META))

    raw = {"front": parse_section(idx, "anteriorData", enum),
           "back": parse_section(idx, "posteriorData", enum)}

    flat = []
    result = {}
    for view, entries in raw.items():
        items = []
        for slug, polys in entries:
            key = SLUG_MAP.get(slug, None)
            items.append({"muscle": key, "polys": polys})
            flat.append((view, key, polys))
        result[view] = items

    minx, miny, maxx, maxy = bounds(flat)
    pad = 4
    result["viewBox"] = f"{minx - pad:.1f} {miny - pad:.1f} {maxx - minx + 2 * pad:.1f} {maxy - miny + 2 * pad:.1f}"

    OUT.write_text(json.dumps(result))
    f = sum(1 for s in result["front"] if s["muscle"])
    bk = sum(1 for s in result["back"] if s["muscle"])
    print(f"wrote {OUT} — front muscles: {f}, back: {bk}, viewBox: {result['viewBox']}")


if __name__ == "__main__":
    main()
