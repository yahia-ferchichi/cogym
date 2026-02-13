"""Initialize the database with all tables."""

from app.db.database import Base, engine
from app.db.models import ComputedMetric, Exercise, Workout  # noqa: F401


def init():
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully.")


if __name__ == "__main__":
    init()
