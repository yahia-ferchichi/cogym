"""Initialize the database with all tables."""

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


def init():
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully.")


if __name__ == "__main__":
    init()
