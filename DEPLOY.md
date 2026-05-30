# Deploying CoGym & Installing It on Your Phone

You don't need the Play Store. CoGym ships as an **installable PWA served by the FastAPI backend**:
one service hosts both the API and the app. Install it on Android either by "Add to Home Screen"
or by packaging a real **APK** with PWABuilder. Here's the whole path.

> **Note on accounts:** CoGym is currently **single-user** (one shared profile). That's perfect for
> *you* as the first user. Before inviting other people, add auth + per-user data (see `ROADMAP.md`
> P0) — don't put a multi-user audience on a single shared database.

---

## 1. Run it locally first (sanity check)

```bash
uv sync --dev
uv run uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** — the mobile app loads (API + PWA on the same origin). The Streamlit
desktop dashboard still exists separately (`uv run streamlit run frontend/streamlit_app.py`), but the
PWA at `/` is what you install on your phone.

---

## 2. Deploy the backend (free tier)

Any host that runs a Python web service works. The app binds to `$PORT` via the start command below.

### Option A — Render (recommended, free)

1. Push this repo to GitHub.
2. On [render.com](https://render.com) → **New → Web Service** → connect the repo.
3. Settings:
   - **Runtime:** Python 3.11+
   - **Build command:** `pip install uv && uv sync`
   - **Start command:** `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. **Environment variables:**
   - `LLM_MODEL=groq/llama-3.3-70b-versatile`
   - `LLM_API_KEY=` your Groq key (free at [console.groq.com](https://console.groq.com))
   - `DATABASE_URL=sqlite:////var/data/cogym.db` (see persistence note below)
5. Deploy. You get a URL like `https://cogym-xxxx.onrender.com`.

> **Free LLM:** Groq's free tier powers parsing & chat at $0 for a single user. Gemini Flash and a
> local Ollama are drop-in alternatives — just change `LLM_MODEL` / `LLM_API_KEY`.

### Option B — Railway / Fly.io

Same idea. Set the start command to
`uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT` and the env vars above.

### Persisting your data

SQLite lives in a file. On hosts with an **ephemeral** filesystem (Render free) it resets on redeploy.
For durable data either:
- attach a **persistent disk/volume** and point `DATABASE_URL` at a path on it (e.g.
  `sqlite:////var/data/cogym.db`), **or**
- use **Postgres** (Render/Railway offer free Postgres): set
  `DATABASE_URL=postgresql+psycopg://USER:PASS@HOST:5432/DBNAME` and add `psycopg[binary]` to deps.
  SQLAlchemy handles the rest — no code changes.

### HTTPS is required for PWA install

All the hosts above give you HTTPS automatically. A PWA can only be installed over HTTPS (or
localhost), so a hosted URL is what makes the "install" work on your phone.

---

## 3. Install on your phone

### Quick way — Add to Home Screen (30 seconds)

1. Open your deployed `https://…` URL in **Chrome on Android** (or Safari on iOS).
2. Menu (⋮) → **Add to Home screen** / **Install app**.
3. CoGym lands on your home screen with its own icon and opens **fullscreen** (no browser bars).

This is a real installed app for daily use — exactly what you asked for.

### Real APK to sideload — PWABuilder (no Play Store)

Want an actual `.apk` file you install directly:

1. Go to [pwabuilder.com](https://www.pwabuilder.com) and enter your deployed URL.
2. It validates the manifest + service worker (both already included here) → **Package for Stores → Android**.
3. Choose **"Generate APK"** (signed test build). Download the `.apk`.
4. On your phone: **Settings → Apps → Special access → Install unknown apps** → allow your browser/files app.
5. Open the `.apk` → **Install**. CoGym is now a sideloaded Android app.

> PWABuilder also produces a Play-Store-ready `.aab` (Trusted Web Activity) if you ever change your
> mind about the store. For sideloading, the signed `.apk` is all you need.

---

## 4. Updating the app

- **App shell / UI:** push code → host redeploys → users get the new shell (the service worker is
  versioned via `CACHE = "cogym-v1"` in `app/static/sw.js`; bump it when you change cached assets).
- **APK:** only needs re-generating if you change the icon/manifest; UI changes flow through
  automatically because the APK loads your live URL.

---

## Checklist

- [ ] `uv run pytest` green (includes PWA-serving tests)
- [ ] App loads at `/` locally
- [ ] Backend deployed with `LLM_API_KEY` set and HTTPS on
- [ ] Data persistence chosen (volume or Postgres)
- [ ] Installed via Add-to-Home-Screen **or** APK from PWABuilder
