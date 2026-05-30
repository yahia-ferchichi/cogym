"""User profile persistence and (de)serialization for the single-user profile."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.db.models import UserProfile


def get_or_create(db: Session) -> UserProfile:
    """Return the single profile row, creating a default one on first access."""
    profile = db.get(UserProfile, 1)
    if profile is None:
        profile = UserProfile(id=1)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def equipment_list(profile: UserProfile) -> list[str]:
    try:
        value = json.loads(profile.equipment or "[]")
        if isinstance(value, list):
            return [str(v) for v in value]
    except (json.JSONDecodeError, TypeError):
        pass
    return ["bodyweight"]


def to_dict(profile: UserProfile) -> dict:
    return {
        "id": profile.id,
        "name": profile.name,
        "goal": profile.goal,
        "experience_level": profile.experience_level,
        "training_frequency": profile.training_frequency,
        "equipment": equipment_list(profile),
        "preferred_style": profile.preferred_style,
        "units": profile.units,
        "onboarded": profile.onboarded,
        "is_premium": profile.is_premium,
    }


def apply_update(db: Session, profile: UserProfile, data: dict, mark_onboarded: bool = False) -> UserProfile:
    for field in (
        "name",
        "goal",
        "experience_level",
        "training_frequency",
        "preferred_style",
        "units",
    ):
        if data.get(field) is not None:
            setattr(profile, field, data[field])
    if data.get("equipment") is not None:
        profile.equipment = json.dumps(list(data["equipment"]))
    if mark_onboarded:
        profile.onboarded = True
    db.commit()
    db.refresh(profile)
    return profile
