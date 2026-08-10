# CoGym — Product Roadmap

_Phase 10. What shipped in this evolution, and what's next — prioritized by impact._

- **P0** = massive impact (do next)
- **P1** = high impact
- **P2** = nice to have

Each item: **Impact / Effort / Risk** and rationale. Impact & Effort 1–5.

---

## ✅ Shipped in this evolution

The product flipped from a **workout logger** to an **AI coach**:

- **Onboarding** (goal, level, frequency, equipment, split, units) → personalization foundation.
- **TODAY coach home** — answers "what should I do today?" with a profile-aware daily plan,
  readiness, split rotation, and honest progressive overload. One-tap "Start This Workout."
- **Habit loop** — day streak (with grace), weekly-goal progress, weekly review narrative.
- **Achievements** — 11 honest, history-based milestones with in-app celebrations (balloons/toasts).
- **PR detection & celebration** — surfaced on the home screen and in the weekly review.
- **Personalized AI** — chat & suggestions now receive the user's full profile context.
- **Deterministic coach engine** — daily plans never depend on the LLM, so they're instant,
  free, and never hallucinate; the LLM adds optional flavor.
- **Monetization scaffold** — Pro tier screen, pricing, value-first upgrade nudges, `is_premium`.
- **Bodyweight tracking** — sidebar quick-log + 7-day moving-average trend chart in Progress; a
  reason to open the app on rest days (the photos/macros depth remains a Pro item below).
- **Config** — `COGYM_API_BASE` env var for the frontend; 24 new tests (78 total, all passing).

---

## P0 — Do next (massive impact)

### 1. Accounts & multi-user data isolation
- **Impact 5 / Effort 4 / Risk 3.** Prerequisite for *any* real monetization or launch. Today one
  database = one user. Need auth (email/OAuth), per-user data scoping, and migrations.
- Rationale: you cannot charge money or ship publicly without this. Everything else compounds on it.

### 2. Payments (Stripe) + server-side feature gating
- **Impact 5 / Effort 3 / Risk 3.** Turns the monetization scaffold into revenue. Stripe Checkout +
  Customer Portal + webhooks → `is_premium`; enforce chat cap / analytics / program-gen gates.
- Rationale: directly unlocks the business model. Depends on P0-1.

### 3. Re-engagement notifications (email / push)
- **Impact 5 / Effort 3 / Risk 2.** "You're 1 session from your weekly goal," streak-at-risk,
  win-back for lapsed users. The single biggest retention lever for habit apps.
- Rationale: retention is the whole game; in-app nudges can't reach a user who didn't open the app.

---

## P1 — High impact

### 0. ✅ Per-set logging — SHIPPED
- Set-by-set entry (set 1: 80×8, set 2: 80×7…) with check-off → auto rest timer, plate calculator,
  exact per-set volume/e1RM, and exercise history inside the demo modal. `ExerciseSet` model +
  `/api/coach/log-detailed`. This closes the core gap vs Strong/Hevy while keeping CoGym's coaching,
  GIFs and last-time hints on top. _(Also shipped from dogfooding: rest timer, last-time hints,
  instant PR celebration, exercise demo GIFs.)_
- **Next within this:** supersets, drop sets, and saved warmup-set templates (StrengthLog-style).


### 4. Adaptive multi-week programs (Pro flagship)
- **Impact 5 / Effort 4 / Risk 3.** Generate a periodized mesocycle that auto-adjusts to logged
  performance. The headline reason to pay for Pro.

### 5. Progress photos & macro tracking _(bodyweight ✅ shipped)_
- **Impact 4 / Effort 3 / Risk 2.** Bodyweight logging + trend is shipped. Next: progress photos
  and macro/calorie targets to complete the body-composition picture (strong Pro hook).

### 6. Plateau detection & smart deloads — ✅ SHIPPED (detection)
- **Impact 4 / Effort 3 / Risk 3.** Flag stalled e1RM, recommend deloads. Real coaching value and a
  natural upgrade trigger.
- Done: `analytics.detect_plateau` flags a still-trained lift with no new e1RM best in its last 3
  sessions and surfaces an evidence-based fix on Today. Smart per-lift auto-deload of the plan
  remains a future extension.

### 7. Native-grade mobile experience
- **Impact 4 / Effort 4 / Risk 3.** Most lifters log at the gym, on a phone, one-handed. Streamlit
  has a ceiling here — evaluate a React/Expo client against the existing FastAPI API. Until then,
  keep the responsive card layouts shipped here.

### 8. Richer exercise library + form guidance
- **Impact 3 / Effort 2 / Risk 1.** Expand beyond ~28 movements; add cues, video links, substitutions
  by available equipment. Improves coaching quality and trust.

---

## P2 — Nice to have

### 9. Replace deprecated `use_container_width`
- **Impact 1 / Effort 2 / Risk 1.** Streamlit deprecated it (removal after 2025-12-31; we're past
  that — currently warning only). Migrate call sites to `width=` to stay forward-compatible.

### 10. Social / accountability
- **Impact 3 / Effort 4 / Risk 3.** Friends, shared PRs, challenges. Strong retention but needs
  accounts + moderation; sequence after P0.

### 11. Rest-timer & in-session logging mode
- **Impact 3 / Effort 3 / Risk 2.** A "workout mode" that logs set-by-set with a rest timer — the
  in-gym moment most fitness apps win on.

### 12. Wearable / Health integrations
- **Impact 3 / Effort 4 / Risk 3.** Apple Health / Google Fit import (bodyweight, HR, sleep → better
  readiness). Pro differentiator.

### 13. Data model hardening
- **Impact 2 / Effort 2 / Risk 2.** Move off raw `create_all` to Alembic migrations; Postgres for
  multi-user; index `Workout.date` / `ComputedMetric.exercise_name`.

---

## Sequencing logic

P0 is a chain: **accounts → payments → notifications**. That chain converts the coaching value
already built into a real, billable, retentive product. P1 deepens the coaching moat (programs,
body tracking, plateau detection) that justifies Pro. P2 broadens reach and polish once the core
business loop works. Build value first (done), then the business plumbing, then breadth.
