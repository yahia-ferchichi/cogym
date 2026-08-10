# CoGym — Monetization Plan

_Phase 8. Goal: a durable, honest revenue model where users happily pay because the product
keeps making them stronger. No dark patterns — retention is earned, and paying users are the
ones getting the most value._

---

## Thesis

CoGym's defensible, paid-worthy asset is the **AI coach**: personalized daily programming that
adapts to your history, goals, and recovery. Logging is a commodity (free everywhere). Coaching
that actually knows you is not. So: **logging and core tracking stay free forever; intelligence
and depth are Pro.**

This is the same shape that works for Strava, Whoop, Fitbod, and Duolingo: a genuinely useful free
tier that builds the habit, and a premium tier that compounds in value the longer you use it.

---

## Tiers

### Free — "Track & Train" (forever free)
The habit-forming core. Must be good enough to use daily.

- Natural-language + manual workout logging
- Deterministic metrics: e1RM, volume, fatigue
- TODAY coach home with a **daily plan** (rule-based engine — always available)
- Streaks, weekly goal, achievements, PR detection
- Progress charts, PR board, muscle distribution
- AI coach chat — **limited** (e.g. 5 messages/day)
- 1 training profile

### Pro — "Your Coach, Unlimited" ($9.99/mo or $59.99/yr)
The intelligence layer. Value grows with history.

- **Unlimited AI coaching chat** (form, nutrition, programming Q&A)
- **Adaptive program generation** — multi-week periodized plans that auto-adjust to logged
  performance (the LLM `/suggest` flow, elevated to full mesocycles)
- **Advanced analytics** — per-muscle weekly volume vs landmarks, fatigue management, plateau
  detection, PR prediction ("you're primed for a bench PR this week")
- **Body & nutrition tracking** — bodyweight trend, progress photos, macro targets
- **Smart deloads** — automatic deload week recommendations
- **Export & integrations** — CSV / Apple Health / Google Fit
- **Priority access** to new features

### (Future) Coach/Teams — $29.99/mo per coach
For PTs managing clients: multiple athlete profiles, shared plans, client dashboards. Roadmap only.

---

## Pricing rationale

- **$9.99/mo** anchors against Fitbod ($12.99), Strava ($11.99), Whoop ($30). We sit at/below the
  fitness-app norm — easy yes for an engaged lifter.
- **$59.99/yr (≈$5/mo, 50% off)** drives annual commitment, which is the single biggest lever on
  LTV and churn. Most revenue should come from annual plans.
- **7-day free trial** on Pro — let the habit and the "my coach knows me" feeling form before
  asking for money. Trial → paid converts best when the user has logged ≥3 sessions, so we time
  the trial offer to *after* first activation, not on signup.

## Upgrade triggers (honest, value-moment based)

Show Pro at the moment the user is hitting a wall the paid tier solves — never with fake scarcity:

1. **Hit the free chat cap** → "You're getting a lot from your coach. Go unlimited with Pro."
2. **Logged 2+ weeks consistently** → "You've built the habit. Pro builds the program around it."
3. **Plateau detected** (e1RM flat 3 weeks) → "Your bench has stalled. Pro's adaptive deloads &
   periodization can break the plateau."
4. **Views advanced analytics / body tracking** → soft gate with a real preview.
5. **Earns a milestone achievement** → celebrate, then offer a trial while motivation is high.

All triggers are capped (no nagging) and dismissible. The free tier never degrades over time.

## Conversion funnel & metrics to watch

- **Activation:** % of new users who complete onboarding AND log ≥1 session in week 1.
- **Habit:** % returning 3+ days/week (the leading indicator of paid conversion).
- **Free→trial→paid:** target 3–5% free→paid over time (healthy for freemium fitness).
- **Annual mix:** target >60% of paid on annual.
- **Churn:** monthly logo churn; watch the "stopped logging" cohort for win-back.

## Implementation status & path

- **Scaffolded now:** `is_premium` flag on the profile, a Pro screen with feature list and pricing,
  value-first upgrade nudges on the home screen, and a demo trial toggle (`/api/profile/premium`).
- **Not implemented (deliberately):** real payment processing. The current architecture (single
  SQLite, no auth) doesn't support billing yet.
- **Path to charge money:**
  1. Add real **accounts/auth** + multi-user data isolation (prerequisite — see ROADMAP P0).
  2. Integrate **Stripe** (Checkout + Customer Portal + webhooks) to set `is_premium`.
  3. Enforce the **feature gates** above server-side (chat cap, analytics, program gen).
  4. Add **trial logic** (trial_ends_at) and lifecycle emails.

The product value is built first; billing is plumbing added once accounts exist. Don't sell access
to a single shared database.
