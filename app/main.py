from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.db.database import Base, engine
from app.db.models import (  # noqa: F401
    Achievement,
    BodyMetric,
    ComputedMetric,
    Exercise,
    UserProfile,
    Workout,
)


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
    return application


app = create_app()
