# CoGym — Current State Report

_Phase 1 Discovery — autonomous product evolution, 2026-05-30_

## What CoGym is today

A **workout logging tool** with an AI parser bolted on. The core loop is: type a workout in
natural language → an LLM parses it to structured JSON → it's stored in SQLite → deterministic
metrics are computed → charts render. There is also an AI chat coach and a one-click "suggest
next workout" button.

## Architecture

```
Streamlit frontend  ──HTTP──>  FastAPI backend
  - streamlit_app.py             - api/routes.py
  - components/                  - services/llm_service.py   (LiteLLM → Groq)
    - dashboard.py               - services/metrics_engine.py (pure math)
    - stats.py                   - db/models.py (Workout, Exercise, ComputedMetric)
    - chat_widget.py             - SQLite (cogym.db)
    - muscle_map.py
    - api_client.py
```

- **Data model:** `Workout` (date, raw_input) → `Exercise` (name, sets, reps, weight, rpe) →
  `ComputedMetric` (estimated_1rm, total_volume, fatigue_score).
- **Metrics:** Epley e1RM, total volume (sets×reps×weight), fatigue (mean volume of last 5
  sessions). All deterministic — no LLM in the math path. This is a real strength.
- **LLM:** parse workout, suggest next workout, chat with workout context. Groq configured.
- **No authentication, no user model.** Single global dataset. One database = one user.

## Existing features

| Area | Feature | Quality |
|------|---------|---------|
| Logging | NL workout parsing | Good — the headline feature works |
| Logging | Manual editable table + add-exercise form | Good |
| Logging | Chat can log a workout ("LOG_IT" signal) | Clever, fragile |
| Metrics | e1RM, volume, fatigue | Solid, deterministic |
| Dashboard | Week selector, 4 stat cards, muscle heatmap | Decent |
| Dashboard | Streak, weekly volume, best e1RM, rest status | Basic but present |
| Stats | e1RM line, volume bars, PR board, muscle radar | Good visuals |
| Coach | "Suggest next workout" button | Buried in sidebar |
| Coach | Floating AI chat widget | Works |
| Data | "Load Example Data" seed (3 weeks PPL) | Great for demos |
| Theme | Dark "gym-bro" green/orange theme | Cohesive |

## User journey (today)

1. Land on a dark dashboard with a hero header and an empty week.
2. Either click "Load Example Data" or open the sidebar to log a workout in NL.
3. See stat cards + an editable table + a muscle heatmap.
4. Maybe discover the Stats tab. Maybe discover the AI Suggest button. Maybe open the chat.
5. Leave. Nothing pulls them back tomorrow.

## Strengths

- **NL logging is genuinely good** — the magic moment ("I typed a sentence and it understood")
  is real and rare.
- **Deterministic metrics** — trustworthy numbers, no hallucinated PRs.
- **Clean, testable backend** — 54 passing tests, good separation of concerns.
- **Cohesive visual identity** — the theme already feels like a fitness product.
- **Charts exist** — progression, PRs, muscle distribution.

## Weaknesses / friction points (the gap to a real coach product)

1. **It's a logger, not a coach.** The product answers "store what I did," not the question users
   actually have every morning: **"What should I do today?"** The one feature that answers that
   (Suggest) is a secondary sidebar button.
2. **No personalization.** No goal, experience level, training frequency, or equipment. The AI
   can't coach because it knows nothing about who it's coaching.
3. **No onboarding.** A new user sees an empty grid with zero guidance.
4. **No reason to return tomorrow.** Streak exists as a number but there's no goal, no
   celebration, no nudge, no milestone, no weekly review. No habit loop.
5. **No accounts / no monetization surface.** Single global DB. Nothing to sell, no one to sell to.
6. **Logging-first information architecture.** Sidebar-driven, desktop-shaped. The primary action
   is hidden behind a collapsed sidebar that is rough on mobile.
7. **PRs aren't celebrated.** Hitting a personal record — the single most motivating event in
   lifting — passes silently.
8. **Suggestion ignores context.** It looks only at recent metrics, not goals or split structure.
9. **Mobile experience untested** — floating chat, collapsed sidebar, wide tables.
10. **Trust gaps** — no explanation of where numbers come from, no empty/loading/error states
    beyond defaults.

## Missing functionality (to become "best AI fitness coach")

- User profile & onboarding (goal, level, frequency, equipment, units).
- A **coach home** that proactively says what to do today and why.
- Readiness / recovery guidance tied to the profile.
- Habit systems: weekly session goal, streak with grace, milestones, achievements, PR celebrations.
- Weekly & monthly review.
- Body-weight / measurement tracking (a major retention hook).
- Monetization tiers and upgrade triggers.

The bones are good. The product just needs to flip from **"a place I record workouts"** to
**"a coach that tells me what to do and notices when I win."** That flip is the entire thesis of
this evolution.
