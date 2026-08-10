from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.db.database import Base, engine
from app.db.models import (  # noqa: F401
    Achievement,
    BodyMetric,
    ComputedMetric,
    Exercise,
    ExerciseSet,
    Goal,
    Routine,
    UserProfile,
    Workout,
)

STATIC_DIR = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    Base.metadata.create_all(bind=engine)

    application = FastAPI(title="CoGym", version="1.0.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(router)

    # --- Serve the installable PWA (mobile app) from the same origin as the API ---
    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

        @application.get("/", include_in_schema=False)
        def pwa_index():
            return FileResponse(STATIC_DIR / "index.html")

        @application.get("/manifest.webmanifest", include_in_schema=False)
        def pwa_manifest():
            return FileResponse(
                STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json"
            )

        @application.get("/sw.js", include_in_schema=False)
        def pwa_sw():
            # Served from root so its scope covers the whole origin.
            resp = FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")
            resp.headers["Cache-Control"] = "no-cache"
            return resp

        @application.get("/favicon.ico", include_in_schema=False)
        def favicon():
            icon = STATIC_DIR / "icons" / "favicon.png"
            if icon.exists():
                return FileResponse(icon, media_type="image/png")
            return Response(status_code=404)

    return application


app = create_app()
