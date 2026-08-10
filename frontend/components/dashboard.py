"""Dashboard tab: day selector, stat cards, editable table, muscle heatmap."""

from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.components import api_client
from frontend.components.muscle_map import ALL_MUSCLE_GROUPS, get_muscle_groups


def _get_week_dates(reference_date: date) -> list[date]:
    """Get Mon-Sun dates for the week containing reference_date."""
    monday = reference_date - timedelta(days=reference_date.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def _compute_streak(workouts: list[dict]) -> int:
    """Count consecutive workout days ending today or yesterday."""
    if not workouts:
        return 0
    workout_dates = sorted({w["date"] for w in workouts}, reverse=True)
    today = date.today()
    streak = 0
    check_date = today

    # Allow starting from today or yesterday
    if workout_dates and workout_dates[0] not in (
        today.isoformat(),
        (today - timedelta(days=1)).isoformat(),
    ):
        return 0

    for d_str in workout_dates:
        d = date.fromisoformat(d_str)
        while check_date > d:
            # Skip rest days (weekends) in streak counting
            check_date -= timedelta(days=1)
        if d == check_date:
            streak += 1
            check_date -= timedelta(days=1)
        else:
            break
    return streak


def _compute_weekly_volume(workouts: list[dict], week_dates: list[date]) -> float:
    """Sum total volume for workouts in the given week."""
    week_strs = {d.isoformat() for d in week_dates}
    total = 0.0
    for w in workouts:
        if w["date"] in week_strs:
            for ex in w.get("exercises", []):
                total += ex["sets"] * ex["reps"] * ex["weight"]
    return total


def _find_latest_pr(workouts: list[dict]) -> str:
    """Find the exercise with the highest e1RM across all workouts."""
    best_name = "—"
    best_e1rm = 0.0
    for w in workouts:
        for ex in w.get("exercises", []):
            if ex["weight"] > 0 and ex["reps"] > 0:
                e1rm = ex["weight"] * (1 + ex["reps"] / 30)
                if e1rm > best_e1rm:
                    best_e1rm = e1rm
                    best_name = ex["name"].title()
    if best_e1rm > 0:
        return f"{best_name} ({best_e1rm:.0f}kg)"
    return "—"


def _rest_suggestion(workouts: list[dict]) -> str:
    """Simple rest suggestion based on recent activity."""
    today = date.today()
    recent_dates = []
    for w in workouts:
        d = date.fromisoformat(w["date"])
        if (today - d).days <= 3:
            recent_dates.append(d)
    if len(recent_dates) >= 3:
        return "Rest day recommended"
    if len(recent_dates) >= 2:
        return "Light session OK"
    return "Ready to train!"


def render_dashboard():
    """Render the complete dashboard tab."""
    # Load all workouts once
    workouts = api_client.list_workouts() or []

    # Week navigation
    if "week_offset" not in st.session_state:
        st.session_state.week_offset = 0

    today = date.today()
    ref_date = today + timedelta(weeks=st.session_state.week_offset)
    week_dates = _get_week_dates(ref_date)

    # Workout dates for dot indicators
    workout_date_set = {w["date"] for w in workouts}

    # Week navigation row
    nav_cols = st.columns([1, 10, 1])
    with nav_cols[0]:
        if st.button("◀", key="prev_week", help="Previous week"):
            st.session_state.week_offset -= 1
            st.rerun()
    with nav_cols[2]:
        if st.button("▶", key="next_week", help="Next week"):
            st.session_state.week_offset += 1
            st.rerun()

    with nav_cols[1]:
        st.markdown(
            f"<p style='text-align:center; color:#888; font-size:0.85rem; margin:0;'>"
            f"{week_dates[0].strftime('%b %d')} — {week_dates[6].strftime('%b %d, %Y')}</p>",
            unsafe_allow_html=True,
        )

    # Day selector
    if "selected_date" not in st.session_state:
        st.session_state.selected_date = today.isoformat()

    day_cols = st.columns(7)
    day_names = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]

    for i, (col, d) in enumerate(zip(day_cols, week_dates, strict=True)):
        with col:
            has_workout = d.isoformat() in workout_date_set
            is_selected = d.isoformat() == st.session_state.selected_date
            is_today = d == today

            label = f"**{day_names[i]}**\n{d.day}"
            if has_workout:
                label += " 🟢"
            if is_today:
                label += " ⬅"

            if st.button(
                label,
                key=f"day_{d.isoformat()}",
                use_container_width=True,
                type="primary" if is_selected else "secondary",
            ):
                st.session_state.selected_date = d.isoformat()
                st.rerun()

    st.markdown("---")

    # Stat cards
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        streak = _compute_streak(workouts)
        st.metric(
            "Workout Streak",
            f"{streak} days" if streak else "0 days",
            help="Consecutive training days",
        )
    with col2:
        vol = _compute_weekly_volume(workouts, week_dates)
        st.metric("Weekly Volume", f"{vol:,.0f} kg", help="Total volume this week")
    with col3:
        pr = _find_latest_pr(workouts)
        st.metric("Best e1RM", pr, help="Highest estimated 1RM")
    with col4:
        rest = _rest_suggestion(workouts)
        st.metric("Rest Status", rest, help="Based on recent training frequency")

    st.markdown("---")

    # Editable workout table for selected date
    selected = st.session_state.selected_date
    st.subheader(f"Workout — {selected}")

    workout_data = api_client.get_workout_by_date(selected)

    if workout_data is None or (isinstance(workout_data, str) and workout_data == "null"):
        workout_data = None

    if workout_data and workout_data.get("exercises"):
        _render_editable_table(workout_data)
    elif workout_data and not workout_data.get("exercises"):
        st.info("Empty workout. Add exercises below.")
        _render_add_exercise_form(workout_data["id"])
    else:
        st.info(f"No workout for {selected}.")
        if st.button("Start Workout", key="start_workout", type="primary"):
            result = api_client.create_empty_workout(selected)
            if result:
                st.rerun()

    st.markdown("---")

    # Muscle group heatmap for the week
    st.subheader("Muscle Group Heatmap — This Week")
    _render_muscle_heatmap(workouts, week_dates)


def _render_editable_table(workout_data: dict):
    """Render editable data table for a workout."""
    exercises = workout_data["exercises"]

    df = pd.DataFrame(
        [
            {
                "id": ex["id"],
                "Exercise": ex["name"],
                "Sets": ex["sets"],
                "Reps": ex["reps"],
                "Weight (kg)": ex["weight"],
                "RPE": ex.get("rpe") or 0.0,
            }
            for ex in exercises
        ]
    )

    edited_df = st.data_editor(
        df,
        column_config={
            "id": st.column_config.NumberColumn("ID", disabled=True, width="small"),
            "Exercise": st.column_config.TextColumn("Exercise", width="medium"),
            "Sets": st.column_config.NumberColumn("Sets", min_value=1, max_value=20, step=1),
            "Reps": st.column_config.NumberColumn("Reps", min_value=1, max_value=100, step=1),
            "Weight (kg)": st.column_config.NumberColumn(
                "Weight (kg)", min_value=0.0, step=2.5, format="%.1f"
            ),
            "RPE": st.column_config.NumberColumn(
                "RPE", min_value=0.0, max_value=10.0, step=0.5, format="%.1f"
            ),
        },
        num_rows="dynamic",
        use_container_width=True,
        key=f"editor_{workout_data['id']}",
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("Save Changes", type="primary", key="save_changes"):
            _save_table_changes(workout_data, df, edited_df)

    # Add exercise form
    _render_add_exercise_form(workout_data["id"])


def _save_table_changes(workout_data: dict, original_df: pd.DataFrame, edited_df: pd.DataFrame):
    """Diff and save changes from the editable table."""
    original_ids = set(original_df["id"].tolist())
    edited_ids = (
        set(edited_df["id"].dropna().astype(int).tolist()) if "id" in edited_df.columns else set()
    )

    # Deleted rows
    deleted = original_ids - edited_ids
    for eid in deleted:
        api_client.delete_exercise(int(eid))

    # Updated rows
    for _, row in edited_df.iterrows():
        if pd.notna(row.get("id")) and int(row["id"]) in original_ids:
            eid = int(row["id"])
            orig_row = original_df[original_df["id"] == eid].iloc[0]
            updates = {}
            if row["Exercise"] != orig_row["Exercise"]:
                updates["name"] = row["Exercise"]
            if row["Sets"] != orig_row["Sets"]:
                updates["sets"] = int(row["Sets"])
            if row["Reps"] != orig_row["Reps"]:
                updates["reps"] = int(row["Reps"])
            if row["Weight (kg)"] != orig_row["Weight (kg)"]:
                updates["weight"] = float(row["Weight (kg)"])
            if row["RPE"] != orig_row["RPE"]:
                updates["rpe"] = float(row["RPE"]) if row["RPE"] else None
            if updates:
                api_client.update_exercise(eid, updates)

    st.success("Changes saved!")
    st.rerun()


def _render_add_exercise_form(workout_id: int):
    """Render a form to add a new exercise to a workout."""
    with st.expander("Add Exercise"), st.form(f"add_exercise_{workout_id}", clear_on_submit=True):
        cols = st.columns([3, 1, 1, 1, 1])
        name = cols[0].text_input("Exercise", placeholder="e.g. bench press")
        sets = cols[1].number_input("Sets", min_value=1, max_value=20, value=3)
        reps = cols[2].number_input("Reps", min_value=1, max_value=100, value=10)
        weight = cols[3].number_input("Weight (kg)", min_value=0.0, step=2.5, value=0.0)
        rpe = cols[4].number_input("RPE", min_value=0.0, max_value=10.0, step=0.5, value=0.0)

        if st.form_submit_button("Add", type="primary"):
            if name.strip():
                exercise = {
                    "name": name.strip().lower(),
                    "sets": int(sets),
                    "reps": int(reps),
                    "weight": float(weight),
                    "rpe": float(rpe) if rpe > 0 else None,
                }
                result = api_client.add_exercise(workout_id, exercise)
                if result:
                    st.success(f"Added {name}!")
                    st.rerun()
            else:
                st.warning("Enter an exercise name.")


def _render_muscle_heatmap(workouts: list[dict], week_dates: list[date]):
    """Render a Plotly heatmap of sets per muscle group per day of the week."""
    day_labels = [d.strftime("%a") for d in week_dates]

    # Build matrix: muscle_group x day_of_week → total sets
    matrix = []
    for muscle in ALL_MUSCLE_GROUPS:
        row = []
        for d in week_dates:
            sets_count = 0
            for w in workouts:
                if w["date"] == d.isoformat():
                    for ex in w.get("exercises", []):
                        if muscle in get_muscle_groups(ex["name"]):
                            sets_count += ex["sets"]
            row.append(sets_count)
        matrix.append(row)

    fig = go.Figure(
        data=go.Heatmap(
            z=matrix,
            x=day_labels,
            y=[m.title() for m in ALL_MUSCLE_GROUPS],
            colorscale=[[0, "#1A1D23"], [0.5, "#006B3F"], [1, "#00FF87"]],
            showscale=True,
            colorbar=dict(title="Sets", tickfont=dict(color="#888")),
            hoverongaps=False,
        )
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#FAFAFA", family="Inter"),
        height=350,
        margin=dict(l=100, r=20, t=20, b=40),
        xaxis=dict(side="top"),
    )

    st.plotly_chart(fig, use_container_width=True)
