"""Drive the CoGym PWA end-to-end in a real browser and record a video.

Doubles as an e2e smoke test and a demo. Injects a visible, animated cursor (with
click ripples) so the recording shows exactly what's being clicked.

Usage:
    COGYM_DEMO_URL=http://localhost:8021 uv run python scripts/record_demo.py
Outputs a .webm into ./demo/ (convert to mp4 with ffmpeg if available).
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = os.environ.get("COGYM_DEMO_URL", "http://localhost:8021")
OUT_DIR = Path(__file__).parent.parent / "demo"
VW, VH = 390, 844

# Injected once per page load: a soft green cursor dot that follows real mouse
# moves, plus an expanding ring on click. pointer-events:none so it never blocks.
CURSOR_JS = """
(() => {
  const ensure = () => {
    if (document.getElementById('pw-cursor')) return;
    const c = document.createElement('div');
    c.id = 'pw-cursor';
    c.style.cssText = `position:fixed;width:26px;height:26px;border-radius:50%;
      background:rgba(0,255,135,.35);border:2px solid #00FF87;
      box-shadow:0 0 14px rgba(0,255,135,.7);left:-50px;top:-50px;
      transform:translate(-50%,-50%);pointer-events:none;z-index:2147483647;
      transition:width .08s,height .08s;`;
    document.body.appendChild(c);
    document.addEventListener('mousemove', (e) => {
      c.style.left = e.clientX + 'px';
      c.style.top = e.clientY + 'px';
    }, true);
    document.addEventListener('mousedown', (e) => {
      c.style.width = '18px'; c.style.height = '18px';
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;left:${e.clientX}px;top:${e.clientY}px;
        width:10px;height:10px;border-radius:50%;border:2px solid #00FF87;
        transform:translate(-50%,-50%);pointer-events:none;z-index:2147483646;
        opacity:.9;transition:all .5s ease-out;`;
      document.body.appendChild(r);
      requestAnimationFrame(() => {
        r.style.width = '70px'; r.style.height = '70px'; r.style.opacity = '0';
      });
      setTimeout(() => r.remove(), 520);
    }, true);
    document.addEventListener('mouseup', () => { c.style.width='26px'; c.style.height='26px'; }, true);
  };
  if (document.body) ensure();
  else window.addEventListener('DOMContentLoaded', ensure);
})();
"""


def main():
    OUT_DIR.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": VW, "height": VH},
            device_scale_factor=2,
            record_video_dir=str(OUT_DIR),
            record_video_size={"width": VW, "height": VH},
            is_mobile=True,
            has_touch=True,
        )
        ctx.add_init_script(CURSOR_JS)
        page = ctx.new_page()

        cursor = {"x": VW / 2, "y": -40}

        def glide(x, y, steps=30):
            page.mouse.move(x, y, steps=steps)
            cursor["x"], cursor["y"] = x, y
            page.wait_for_timeout(150)

        def tap(selector, settle=700, steps=30):
            el = page.wait_for_selector(selector, timeout=15000)
            el.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            box = el.bounding_box()
            if not box:
                raise RuntimeError(f"no box for {selector}")
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            glide(x, y, steps=steps)
            # Glide the cursor for show, but click the element directly — a raw
            # coordinate click can land on the fixed bottom nav that overlaps a
            # full-width button's center, silently navigating away instead.
            el.click()
            page.wait_for_timeout(settle)

        def type_into(selector, text, settle=500):
            el = page.wait_for_selector(selector, timeout=15000)
            box = el.bounding_box()
            glide(box["x"] + 20, box["y"] + box["height"] / 2)
            el.click()
            el.type(text, delay=55)
            page.wait_for_timeout(settle)

        def beat(ms=900):
            page.wait_for_timeout(ms)

        # --- Load ---
        page.goto(URL, wait_until="networkidle")
        beat(1400)

        # --- Onboarding ---
        type_into("#ob-name", "Yahia")
        beat(400)
        tap('#ob-goal .choice[data-k="build_muscle"]')
        tap('#ob-level .choice[data-k="intermediate"]')
        tap('#ob-style .choice[data-k="push_pull_legs"]')
        tap('#ob-equip .chip[data-k="machine"]')
        tap('#ob-equip .chip[data-k="kettlebell"]')
        beat(500)
        tap("#ob-submit", settle=2600)  # builds plan, lands on Today

        # --- Today: read the plan, start the workout ---
        beat(1600)
        # scroll through the coach card + plan
        for _ in range(3):
            page.mouse.wheel(0, 230)
            beat(650)
        page.evaluate("window.scrollTo({top:0,behavior:'smooth'})")
        beat(900)

        # --- Peek at an exercise demo (GIF + how-to) ---
        try:
            tap(".plan-item.tappable", settle=1200)
            beat(2000)
            tap(".modal-close", settle=800)
            page.evaluate("window.scrollTo({top:0,behavior:'smooth'})")
            beat(600)
        except Exception as e:  # noqa: BLE001
            print("guide demo skipped:", e)

        # --- Review & edit the session BEFORE validating (per-set, autonomy) ---
        # Guarded as a whole: if any in-gym step is flaky the recording still
        # continues through the rest of the tour and a video is always produced.
        try:
            tap("#start-workout", settle=1400)  # opens the editable per-set review
            beat(900)
            try:
                type_into('.sess-row[data-i="0"] .set-f[data-k="weight"]', "72.5", settle=400)
            except Exception as e:  # noqa: BLE001
                print("weight fill skipped:", e)
            # plate-math peek
            try:
                tap('.s-wt[data-i="0"]', settle=1500)
                tap(".modal-close", settle=700)
            except Exception as e:  # noqa: BLE001
                print("plate peek skipped:", e)
            # check off the first set -> auto rest timer kicks in
            try:
                tap('.set-done[data-i="0"][data-j="0"]', settle=1800)
            except Exception as e:  # noqa: BLE001
                print("set check skipped:", e)
            # drop an exercise we skipped today
            try:
                page.mouse.wheel(0, 320)
                beat(500)
                tap(".sess-row:last-of-type .s-del", settle=900)
            except Exception as e:  # noqa: BLE001
                print("skip-delete skipped:", e)
            beat(600)
            tap("#sess-log", settle=2800)  # validate what I actually did
            beat(2000)
        except Exception as e:  # noqa: BLE001
            print("session editor section skipped:", e)
            page.evaluate("switchView && switchView('today')")
            beat(900)

        # --- Log a bodyweight ---
        try:
            type_into("#bw", "82.5")
            tap("#bw-save", settle=1600)
        except Exception as e:  # noqa: BLE001
            print("bodyweight step skipped:", e)

        # --- Progress tab ---
        tap('.nav-btn[data-view="progress"]', settle=1800)
        beat(900)
        for _ in range(4):
            page.mouse.wheel(0, 260)
            beat(700)
        page.evaluate("window.scrollTo({top:0,behavior:'smooth'})")
        beat(800)

        # --- Explore: interactive body map (tap a muscle, rotate front/back) ---
        tap('.nav-btn[data-view="explore"]', settle=1500)
        beat(700)
        for sel in ('.bm-region[data-m="chest"]', "#bm-rotate", '.bm-region[data-m="hamstrings"]'):
            try:
                tap(sel, settle=1000)
            except Exception as e:  # noqa: BLE001
                print("bodymap tap skipped:", e)
        beat(400)
        # open one exercise's demo (GIF + how-to) then close
        try:
            tap(".ex-row", settle=2000)
            tap(".modal-close", settle=800)
        except Exception as e:  # noqa: BLE001
            print("explore guide skipped:", e)
        beat(600)

        # --- Log tab + natural-language workout (parse → review → confirm) ---
        tap('.nav-btn[data-view="log"]', settle=1400)
        type_into("#log-text", "Bench press 4x8 at 70kg RPE 8, pull ups 3x10")
        tap("#log-btn", settle=6000)  # LLM parse → opens the review editor
        beat(1500)
        try:  # confirm the parsed session in the editor
            tap("#sess-log", settle=2600)
        except Exception as e:  # noqa: BLE001
            print("nl-log confirm skipped:", e)
        beat(1500)

        # --- Coach chat ---
        tap('.nav-btn[data-view="coach"]', settle=1200)
        type_into("#chat-input", "What should I focus on to build my chest?")
        tap("#chat-send", settle=7000)  # LLM reply
        beat(2500)

        # --- Back to Today for a clean ending ---
        tap('.nav-btn[data-view="today"]', settle=1800)
        beat(1500)

        page.close()
        ctx.close()
        browser.close()

    videos = sorted(OUT_DIR.glob("*.webm"), key=lambda f: f.stat().st_mtime)
    if videos:
        print("VIDEO:", videos[-1])
    else:
        print("No video produced")


if __name__ == "__main__":
    main()
