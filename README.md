# CoGym

**AI-powered workout copilot** — log workouts in natural language, get structured metrics and intelligent training suggestions.

[![CI](https://github.com/yahiaferchichi/cogym/actions/workflows/ci.yml/badge.svg)](https://github.com/yahiaferchichi/cogym/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-All%20Rights%20Reserved-red.svg)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

---

## What It Does

Type your workout in plain English. The LLM parses it into structured data, stores it in SQLite, computes performance metrics deterministically, and suggests your next session.

```
"Bench press 4x8 at 80kg RPE 8, squats 3x5 at 120kg"
```

↓ LLM parses → stores → computes metrics → tracks progress → suggests next workout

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

# Start the API
uv run uvicorn app.main:app --reload

# In another terminal — start the frontend
uv run streamlit run frontend/streamlit_app.py
```

The API runs at `http://localhost:8000` and the UI at `http://localhost:8501`.

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/workouts` | Parse natural language text → store workout + compute metrics |
| `GET` | `/api/workouts` | List all workouts with exercises |
| `GET` | `/api/workouts/{id}` | Get a single workout |
| `GET` | `/api/metrics/{exercise_name}` | Get metrics history for an exercise |
| `GET` | `/api/exercises/names` | List unique exercise names |
| `POST` | `/api/suggest` | Generate next workout suggestion via LLM |

Interactive docs available at `http://localhost:8000/docs` (Swagger UI).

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
│   │   ├── llm_service.py      # LLM calls via LiteLLM (parse + suggest)
│   │   └── metrics_engine.py   # Deterministic metrics: volume, e1RM, fatigue
│   └── api/
│       └── routes.py           # API route handlers
├── frontend/
│   └── streamlit_app.py        # Streamlit UI with Plotly charts
└── tests/
    ├── conftest.py             # Fixtures: in-memory DB, test client
    ├── test_api.py             # API endpoint tests (mocked LLM)
    ├── test_metrics_engine.py  # Metrics pure function tests
    └── test_schemas.py         # Pydantic schema validation tests
```

## License

Copyright (c) 2025 Yahia Ferchichi. All rights reserved. See [LICENSE](LICENSE).
