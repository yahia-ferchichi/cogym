"""Headless QA smoke test — drive every screen and fail on console/page errors.

Run against a running backend:
    COGYM_DEMO_URL=http://localhost:8024 uv run python scripts/qa_smoke.py
Exits non-zero if any JS console error or uncaught page error is seen.
"""

from __future__ import annotations

import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("COGYM_DEMO_URL", "http://localhost:8000")


def main() -> int:
    errors: list[str] = []

    def safe(label, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            print(f"  · skipped {label}: {str(e)[:80]}")

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.on("console", lambda m: errors.append(f"console.error: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        pg.goto(URL, wait_until="networkidle")
        pg.wait_for_timeout(1500)

        for v in ["log", "explore", "progress", "coach", "today"]:
            safe(f"nav {v}", lambda v=v: (pg.click(f'.nav-btn[data-view="{v}"]'), pg.wait_for_timeout(900)))

        safe("explore", lambda: pg.click('.nav-btn[data-view="explore"]'))
        pg.wait_for_timeout(700)
        # Interactive body map: tap muscles on front, rotate, tap more on back.
        for m in ["chest", "biceps", "quads", "core", "shoulders"]:
            safe(f"muscle {m}", lambda m=m: (pg.click(f'.bm-region[data-m="{m}"]'), pg.wait_for_timeout(250)))
        safe("rotate", lambda: (pg.click("#bm-rotate"), pg.wait_for_timeout(400)))
        for m in ["back", "glutes", "hamstrings", "triceps", "calves"]:
            safe(f"muscle {m}", lambda m=m: (pg.click(f'.bm-region[data-m="{m}"]'), pg.wait_for_timeout(250)))
        # Open a demo, then jump into the session editor from it — works on any
        # day (no dependency on today's plan / rest-day state), so the editor
        # power-features below are always exercised.
        safe("open guide", lambda: (pg.click(".ex-row >> nth=0"), pg.wait_for_timeout(900)))
        safe("guide->session", lambda: (pg.click("#guide-add"), pg.wait_for_timeout(1200)))

        # session editor power features (reliably reachable via the guide above)
        safe("add set", lambda: (pg.click('.set-add[data-i="0"]'), pg.wait_for_timeout(300)))
        safe("plate", lambda: (pg.click('.s-wt[data-i="0"]'), pg.wait_for_timeout(500), pg.click(".modal-close")))
        safe("warmup", lambda: (pg.click('.set-warm[data-i="0"]'), pg.wait_for_timeout(500), pg.click(".modal-close")))
        safe("guide-in-editor", lambda: (pg.click('.s-guide[data-i="0"]'), pg.wait_for_timeout(700), pg.click(".modal-close")))
        # Swap the first exercise for a same-muscle alternative, then confirm the
        # old lift's load was cleared (regression: a 60kg bench became 60kg push-ups).
        safe("swap open", lambda: (pg.click('.s-swap[data-i="0"]'), pg.wait_for_timeout(900)))
        if pg.query_selector(".swap-pick"):
            safe("swap pick", lambda: (pg.click(".swap-pick >> nth=0"), pg.wait_for_timeout(700)))
            wt = pg.query_selector('.set-f.wt[data-i="0"][data-j="0"]')
            if wt and (wt.input_value() or "").strip() not in ("", "0"):
                errors.append(f"swap: stale weight carried to new lift ({wt.input_value()!r})")
        elif pg.query_selector(".modal-close"):
            pg.click(".modal-close")
        safe("rest", lambda: (pg.click('.rest-btns [data-sec="60"]'), pg.wait_for_timeout(500)))
        safe("check set", lambda: (pg.click('.set-done[data-i="0"][data-j="0"]'), pg.wait_for_timeout(600)))
        safe("log", lambda: (pg.click("#sess-log"), pg.wait_for_timeout(2500)))

        safe("progress", lambda: (pg.click('.nav-btn[data-view="progress"]'), pg.wait_for_timeout(1400)))
        # The session logged above must light up a calendar cell — the training
        # calendar is a consistency heatmap, so a trained day can never be blank
        # (regression guard: it used to stay grey when volume/weight was 0).
        lit = pg.eval_on_selector_all(
            ".cal-cell:not(.lvl0):not(.cal-future)",
            "els => els.filter(e => e.title && !/^\\s*$/.test(e.title)).length",
        )
        if lit < 1:
            errors.append("calendar: trained day did not light up (0 non-empty lit cells)")
        safe("today", lambda: (pg.click('.nav-btn[data-view="today"]'), pg.wait_for_timeout(900)))

        # Isometric holds must log in seconds with no weight column (regression
        # guard: a plank used to render REPS + a meaningless KG field).
        pg.evaluate("openSession([{name:'plank',sets:3,reps:30,is_hold:true}],'QA')")
        pg.wait_for_timeout(500)
        head = pg.eval_on_selector(".set-head", "e => e.innerText")
        if "SECS" not in head or "KG" in head:
            errors.append(f"hold editor: expected SECS and no KG header, got {head!r}")
        if len(pg.query_selector_all(".set-blank")) < 1:
            errors.append("hold editor: weight cell not blanked for a hold")

        b.close()

    print(f"\n=== QA: {len(errors)} console/page error(s) ===")
    for e in errors[:40]:
        print("  -", e[:170])
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
