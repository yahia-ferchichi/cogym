# Autopilot Log — what changed while you were away

A digest of the autonomous work on branch `coach-transformation` (all **local**,
nothing pushed). Tests green, lint clean, QA 0 console errors throughout. Live app
runs at `http://localhost:8002`.

> Every change was additive & reversible — no auth, no payments, no risky DB
> migrations. Each cycle: critique → implement → `pytest` + `qa_smoke.py` +
> screenshot-verify → commit only if green.

## The big arc
CoGym went from a workout **logger** → a complete **AI fitness coach**, then got
hardened and polished cycle-by-cycle.

## By area

**Coaching & home (TODAY)**
- Profile onboarding; deterministic daily plan (split rotation, readiness, honest
  progressive overload); session summary (sets + est. time).
- **Credible prescriptions**: isometrics (plank) are programmed as timed holds
  ("3 × 30s", brace cue), bodyweight moves progress by reps, and only genuinely
  loaded lifts say "pick a weight" — no more telling you to load a plank.
- AI coach chat (profile + goals aware), now with markdown replies, quick-prompts,
  and a Clear control.
- Already-trained state shows what you logged; rest days show a recovery card.

**In-gym logging (beats Strong/Hevy on parity + coaching)**
- Per-set logging (reps/weight/RPE) with check-off → **auto rest timer** (remembers
  your preferred length), **plate calculator**, **warm-up ramp**, live e1RM, and an
  **in-the-moment "🏆 PR!"** (now also for bodyweight **rep PRs**). Review-&-edit
  before validating. "Repeat last workout".
- **Swap an exercise** (⇄) for a same-muscle alternative filtered to your gear —
  rack taken? one tap, no retyping.
- **Natural-language logging** ("bench 4×8 70kg…") now parses → drops into the
  review editor → you confirm. No more silently saving the AI's misread.

**Explore**
- Interactive **anatomical body map** (tap a muscle, rotate front/back) → exercises
  filtered by your equipment, each with an **animated demo GIF + how-to**, your best,
  and "Start a session with this". (Muscle map: react-body-highlighter, MIT — see
  `CREDITS.md`. GIFs: Free Exercise DB, public domain.)

**Progress & retention**
- Personal Records board, e1RM charts, **12-week training calendar heatmap**,
  weekly **volume-per-muscle vs 10–20-set landmark**, bodyweight trend.
- **Bodyweight rep-PRs**: calisthenics moves (pull-ups/dips/push-ups) log weight 0
  so e1RM was always 0 — the guide now shows "Best set: N reps" so skill progress
  toward the bodyweight goals CoGym pushes is finally visible.
- Forgiving **week streak** (rest-day safe), identity "votes", **15 achievements**,
  **goals with live progress bars** (e.g. Deadlift 93/100 kg), shareable progress card.
- **Goal-hit celebration**: a measurable goal reaching 100% turns gold ("🎉 Goal
  smashed — tap ✅ to log it!") with a one-time toast — the moment is no longer silent.
- **Rest-day autonomy**: a fatigued day recommends rest but offers a one-tap
  *lighter* session for anyone who feels good — recommendation, not a lock.
- **Plateau detection**: flags a still-trained lift with no new e1RM best in 3
  sessions and the plan deloads that lift to break the stall.
- Weekly goal shown as glanceable session dots (●●○); on-brand green sliders.

**Platform**
- Installable **PWA** (served by FastAPI, offline shell + Explore precache),
  Settings screen (edit profile, units, Pro toggle), **CSV data export**,
  delete-a-workout, configurable API base, dumbbell logo identity.

**Quality**
- 149 tests; `scripts/qa_smoke.py` drives every screen incl. the full editor;
  `scripts/record_demo.py` records the cursor demo (`demo/cogym_demo.mp4`).
- Self-caught & fixed bugs: lb/kg shown as kg in several places (now unit-free plan
  notes); "deload" message before a week started; Explore "0 quads" muscle-name
  mismatch; QA-harness selector drift; **duplicate metric rows on same-day re-log**;
  **false PR before the bests snapshot loaded**; unstyled white swap button; guide
  "YOUR PROGRESS" interrupting the how-to; raw 502 leaking into chat (now a calm
  fallback); "New PR!" achievement unlocking without a measurable PR.

## Docs to skim
`RESEARCH.md` (retention science + sources), `COMPETITIVE.md` (how we beat
Strong/Hevy/Fitbod), `DOGFOODING.md` (a week as a lifter), `MONETIZATION_PLAN.md`,
`ROADMAP.md`, `DEPLOY.md`, `CREDITS.md`.

## Your calls (I won't do these unprompted — outward-facing / architectural)
1. **Push to GitHub** for backup (all 49 commits are local-only).
2. **Accounts + Stripe** — the path to actually charge money (needs multi-user auth).
3. **Push/email notifications** — timed to the week-3 dip & week-6 crisis (needs hosting).

Say the word on any and I'll take it on.
