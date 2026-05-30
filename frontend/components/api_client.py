"""Centralized API client for all backend calls."""

import os

import requests
import streamlit as st

API_BASE = os.environ.get("COGYM_API_BASE", "http://localhost:8000").rstrip("/") + "/api"
TIMEOUT = 30
TIMEOUT_LONG = 60


def _handle_error(resp: requests.Response) -> None:
    """Raise with user-friendly error."""
    try:
        resp.raise_for_status()
    except requests.exceptions.HTTPError as e:
        detail = resp.json().get("detail", resp.text) if resp.content else str(e)
        raise requests.exceptions.HTTPError(detail) from e


def _api_get(path: str, timeout: int = TIMEOUT):
    try:
        resp = requests.get(f"{API_BASE}{path}", timeout=timeout)
        _handle_error(resp)
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the backend running?")
        return None


def _api_post(
    path: str, json_data: dict | None = None, params: dict | None = None, timeout: int = TIMEOUT
):
    try:
        resp = requests.post(f"{API_BASE}{path}", json=json_data, params=params, timeout=timeout)
        _handle_error(resp)
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the backend running?")
        return None


def _api_put(path: str, json_data: dict | None = None, timeout: int = TIMEOUT):
    try:
        resp = requests.put(f"{API_BASE}{path}", json=json_data, timeout=timeout)
        _handle_error(resp)
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the backend running?")
        return None


def _api_delete(path: str, timeout: int = TIMEOUT):
    try:
        resp = requests.delete(f"{API_BASE}{path}", timeout=timeout)
        _handle_error(resp)
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the backend running?")
        return None


# --- Workout Endpoints ---


def list_workouts():
    return _api_get("/workouts")


def get_workout_by_date(date_str: str):
    return _api_get(f"/workouts/by-date/{date_str}")


def create_empty_workout(date_str: str):
    return _api_post("/workouts/create-empty", params={"date_str": date_str})


def log_workout(text: str):
    return _api_post("/workouts", json_data={"text": text}, timeout=TIMEOUT_LONG)


# --- Exercise Endpoints ---


def add_exercise(workout_id: int, exercise: dict):
    return _api_post(f"/workouts/{workout_id}/exercises", json_data=exercise)


def update_exercise(exercise_id: int, updates: dict):
    return _api_put(f"/exercises/{exercise_id}", json_data=updates)


def delete_exercise(exercise_id: int):
    return _api_delete(f"/exercises/{exercise_id}")


def list_exercise_names():
    return _api_get("/exercises/names")


# --- Metrics ---


def get_metrics(exercise_name: str):
    return _api_get(f"/metrics/{exercise_name}")


# --- Suggestions ---


def suggest_workout():
    return _api_post("/suggest", timeout=TIMEOUT_LONG)


# --- Chat ---


def send_chat_message(message: str, history: list[dict]):
    return _api_post(
        "/chat", json_data={"message": message, "history": history}, timeout=TIMEOUT_LONG
    )


# --- Seed ---


def seed_data():
    return _api_post("/seed")


# --- Profile ---


def get_profile():
    return _api_get("/profile")


def update_profile(updates: dict):
    return _api_put("/profile", json_data=updates)


def onboard(profile: dict):
    return _api_post("/profile/onboard", json_data=profile)


def set_premium(value: bool):
    return _api_post("/profile/premium", json_data={"is_premium": value})


# --- Coach ---


def coach_today():
    return _api_get("/coach/today", timeout=TIMEOUT_LONG)


def coach_insights():
    return _api_get("/coach/insights")


def accept_plan():
    return _api_post("/coach/accept-plan", timeout=TIMEOUT_LONG)


# --- Achievements ---


def list_achievements():
    return _api_get("/achievements")


def all_achievements():
    return _api_get("/achievements/all")


# --- Body metrics ---


def log_bodyweight(weight_kg: float, note: str | None = None):
    return _api_post("/body", json_data={"weight_kg": weight_kg, "note": note})


def list_bodyweight():
    return _api_get("/body")


def latest_bodyweight():
    return _api_get("/body/latest")
