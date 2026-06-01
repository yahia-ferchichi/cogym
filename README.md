# CoGym

**Your AI fitness coach** — opens on _"what should I do today?"_, builds you a personalized daily
plan, tracks your progress, and keeps you consistent. Log workouts in plain English; get honest
metrics, streaks, achievements, and adaptive coaching.

[![CI](https://github.com/yahiaferchichi/cogym/actions/workflows/ci.yml/badge.svg)](https://github.com/yahiaferchichi/cogym/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-All%20Rights%20Reserved-red.svg)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

---

## What It Does

CoGym is a coach, not just a logbook. After a 30-second onboarding (goal, experience, frequency,
equipment, split), it greets you each day with a **personalized plan** and a reason to train:

- **TODAY home** — a profile-aware daily plan with readiness guidance, split rotation, and honest
  progressive overload. Start the session in one tap. The plan engine is deterministic, so it's
  instant, free, and never hallucinates.
- **Habit loop** — day streaks, weekly-goal progress, a weekly review, achievements, and PR
  celebrations that fire the moment you hit one.
- **Natural-language logging** — type it, the LLM structures it:

  ```
  "Bench press 4x8 at 80kg RPE 8, squats 3x5 at 120kg"
  ```

- **Per-set logging in the gym** — review & edit the plan, log set-by-set (reps/weight/RPE), check
  off a set to auto-start the **rest timer**, **plate calculator**, **warm-up ramp**, live e1RM, and
  a "🏆 PR!" the instant you beat your best.
- **Exercise demos** — tap any exercise for an animated GIF, how-to, and your progress.
- **Explore** — an interactive **anatomical body map**: tap a muscle (rotate front/back), filter by
  your equipment, and browse matching exercises.
- **Routines & goals** — save reusable sessions; set goals (muscle-up, L-sit…) that steer the coach.
- **AI coach chat** — personalized with your full profile, goals, and recent training.
- **Progress** — Personal Records board, e1RM progression, training-calendar heatmap, weekly
  volume-per-muscle vs landmarks, bodyweight trend, and an achievement gallery.

Every retention mechanic is grounded in research (self-determination theory, identity-based habits,
honest streak design, training science) — see **[`RESEARCH.md`](RESEARCH.md)** for the synthesis with
sources, **[`COMPETITIVE.md`](COMPETITIVE.md)** for how CoGym beats Strong/Hevy/Fitbod, and
`CURRENT_STATE_REPORT.md` / `PRODUCT_AUDIT.md` / `MONETIZATION_PLAN.md` / `ROADMAP.md` for the rest of
the product thinking.

Research-driven features include a **fitness-appropriate week streak** (forgives rest days + one
missed week — no guilt), **identity reinforcement** ("vote #N toward becoming someone who trains"),
**weekly volume-per-muscle vs the 10–20-set landmark**, and a one-tap **shareable progress card**.

## 📱 Install it on your phone (no Play Store)

CoGym ships an **installable mobile app (PWA)** served by the backend at `/`. Run the API, open it
on your phone, and **Add to Home Screen** — or package a real **APK** with PWABuilder. Full steps in
[`DEPLOY.md`](DEPLOY.md) (free Render hosting + Groq's free LLM tier = $0 to run for one user).

```bash
uv run uvicorn app.main:app --port 8000   # then open http://localhost:8000 (API + app, one origin)
```

A 60-second end-to-end demo (recorded by driving the real app in a browser) lives at
[`demo/cogym_demo.mp4`](demo/cogym_demo.mp4). Regenerate it anytime:

```bash
uv run uvicorn app.main:app --port 8023 &   # fresh DB recommended
COGYM_DEMO_URL=http://localhost:8023 uv run python scripts/record_demo.py
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | FastAPI + SQLAlchemy + SQLite |
| **LLM** | LiteLLM (Groq / Ollama / OpenAI / Anthropic) |
| **Frontend** | Streamlit + Plotly |
| **Testing** | pytest + pytest-cov |
| **Linting** | Ruff + pre-commit |
| **CI** | GitHub Actions |
| **Package Manager** | uv |

## Architecture

```
┌─────────────┐    POST /api/workouts    ┌──────────────┐
│  Streamlit   │ ──────────────────────── │   FastAPI     │
│  Frontend    │ ◄─────────────────────── │   Backend     │
└─────────────┘    JSON response          └──────┬───────┘
                                                  │
                           ┌──────────────────────┼──────────────────────┐
                           │                      │                      │
                    ┌──────▼──────┐       ┌───────▼───────┐     ┌───────▼───────┐
                    │ LLM Service │       │Metrics Engine │     │   SQLite DB   │
                    │  (LiteLLM)  │       │  (pure math)  │     │               │
                    └─────────────┘       └───────────────┘     └───────────────┘
```

## Quickstart

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- An LLM provider (Groq free tier, Ollama local, or any LiteLLM-compatible API)

### Setup

```bash
# Clone
git clone https://github.com/yahiaferchichi/cogym.git
cd cogym

# Install dependencies
uv sync --dev

# Configure environment
cp .env.example .env
# Edit .env with your LLM provider and API key

# Initialize database
uv run python init_db.py

# Start the API + app (the PWA is served at /)
uv run uvicorn app.main:app --reload
```

Open **`http://localhost:8000`** — that's the installable PWA (the primary app)
on the same origin as the API. Interactive API docs are at `/docs`.

> Optional: a separate Streamlit desktop dashboard also exists —
> `uv run streamlit run frontend/streamlit_app.py` (serves at `:8501`). It's not
> required to use CoGym; the PWA at `/` is the main experience.

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/workouts` | Parse natural language text → store workout + compute metrics |
| `GET` | `/api/workouts` | List all workouts with exercises |
| `GET` | `/api/workouts/{id}` | Get a single workout |
| `GET` | `/api/metrics/{exercise_name}` | Get metrics history for an exercise |
| `GET` | `/api/exercises/names` | List unique exercise names |
| `POST` | `/api/suggest` | Generate next workout suggestion via LLM (profile-aware) |
| `POST` | `/api/chat` | AI coach chat (can log workouts, profile-aware) |
| `GET` | `/api/profile` | Get the user profile (auto-creates default) |
| `PUT` | `/api/profile` | Update profile fields |
| `POST` | `/api/profile/onboard` | Complete onboarding (marks profile onboarded) |
| `GET` | `/api/coach/today` | Personalized daily plan (deterministic) |
| `GET` | `/api/coach/insights` | Streak, week-streak, weekly goal, volume trend, PRs, identity, review |
| `GET` | `/api/coach/volume` | Weekly sets per muscle vs the 10–20-set landmark |
| `POST` | `/api/coach/accept-plan` | Log today's workout from the coach's plan |
| `POST` | `/api/coach/log-session` | Log a reviewed/edited session (one set spec per exercise) |
| `POST` | `/api/coach/log-detailed` | Log a session with per-set detail (set-by-set reps/weight/RPE) |
| `DELETE` | `/api/workouts/{id}` | Delete a workout (and its metrics for that day) |
| `POST` | `/api/exercises/last` | Last logged set per exercise (for "last time" hints) |
| `GET` | `/api/exercises/bests` | All-time best e1RM per exercise (PR board/badges) |
| `GET` | `/api/achievements` / `/all` | Unlocked achievements / all with flags |
| `GET`·`POST`·`DELETE` | `/api/goals` | Aspirational goals that steer the AI coach |
| `GET`·`POST`·`DELETE` | `/api/routines` | Save & reuse workout templates |
| `POST` | `/api/profile/premium` | Toggle Pro (demo) |
| `GET` | `/api/share/card.png` | Server-rendered shareable progress card |
| `POST`·`GET` | `/api/body` (+`/latest`) | Log/upsert + read bodyweight |

Interactive docs available at `http://localhost:8000/docs` (Swagger UI).

The Streamlit frontend reads `COGYM_API_BASE` (default `http://localhost:8000`) to locate the API.

## Metrics (Deterministic — No LLM)

All metrics are computed with pure math after each logged workout:

| Metric | Formula |
|--------|---------|
| **Total Volume** | `sets × reps × weight` |
| **Estimated 1RM** | Epley: `weight × (1 + reps / 30)` |
| **Fatigue Score** | Mean total volume of last 5 sessions per exercise |

## LLM Providers

CoGym uses [LiteLLM](https://docs.litellm.ai/docs/providers) — swap providers by editing `.env`:

```bash
# Groq (free tier)
LLM_MODEL=groq/llama-3.3-70b-versatile
LLM_API_KEY=gsk_...

# Ollama (free, local)
LLM_MODEL=ollama/llama3.1
LLM_API_BASE=http://localhost:11434

# OpenAI
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-...

# Anthropic
LLM_MODEL=anthropic/claude-sonnet-4-5-20250929
LLM_API_KEY=sk-ant-...
```

## Development

```bash
# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=app --cov-report=term-missing

# Lint
uv run ruff check .

# Format
uv run ruff format .

# Install pre-commit hooks
uv run pre-commit install
```

## Project Structure

```
cogym/
├── .github/workflows/ci.yml   # GitHub Actions CI
├── .pre-commit-config.yaml     # Pre-commit hooks (ruff, trailing whitespace, etc.)
├── pyproject.toml              # Project config, dependencies, ruff/pytest settings
├── .env.example                # Environment template
├── init_db.py                  # Database initialization script
├── app/
│   ├── main.py                 # FastAPI app factory
│   ├── config.py               # Settings from .env via pydantic-settings
│   ├── db/
│   │   ├── database.py         # Engine, session factory, get_db dependency
│   │   └── models.py           # SQLAlchemy ORM models
│   ├── schemas/
│   │   └── workout.py          # Pydantic request/response models
│   ├── services/
│   │   ├── llm_service.py      # LLM calls via LiteLLM (parse, suggest, chat — profile-aware)
│   │   ├── metrics_engine.py   # Deterministic metrics: volume, e1RM, fatigue
│   │   ├── analytics.py        # Pure stats: streaks, weekly volume/sessions, PRs
│   │   ├── exercise_library.py # Movement library powering the deterministic coach
│   │   ├── coach_service.py    # Daily plan + insights engine ("what do I do today?")
│   │   ├── achievements.py     # Honest, history-based milestone engine
│   │   ├── profile_service.py  # User profile persistence
│   │   └── seed_data.py        # Example training data
│   └── api/
│       └── routes.py           # API route handlers
├── frontend/
│   ├── streamlit_app.py        # App shell: onboarding gate + TODAY/PLAN/PROGRESS nav
│   └── components/
│       ├── today.py            # Coach-first home (daily plan, streak, achievements)
│       ├── onboarding.py       # First-run personalization wizard
│       ├── dashboard.py        # PLAN: week view + editable workout table
│       ├── stats.py            # PROGRESS: charts, PR board, achievement gallery
│       ├── settings.py         # Profile editor + Pro upgrade screen
│       ├── chat_widget.py      # Floating AI coach chat
│       ├── muscle_map.py       # Exercise → muscle-group mapping
│       └── api_client.py       # Backend client (COGYM_API_BASE configurable)
└── tests/
    ├── conftest.py             # Fixtures: in-memory DB, test client
    ├── test_api.py             # API endpoint tests (mocked LLM)
    ├── test_coach.py           # Coach, analytics, achievements, profile tests
    ├── test_metrics_engine.py  # Metrics pure function tests
    └── test_schemas.py         # Pydantic schema validation tests
```

## License & Credits

Application code: Copyright (c) 2025 Yahia Ferchichi. All rights reserved. See [LICENSE](LICENSE).

Bundled open-licensed assets (anatomical muscle map — MIT; exercise GIFs &
instructions — public domain; fonts — OFL) are attributed in [CREDITS.md](CREDITS.md).
