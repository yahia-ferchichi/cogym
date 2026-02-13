import pandas as pd
import plotly.express as px
import requests
import streamlit as st

API_BASE = "http://localhost:8000/api"

st.set_page_config(page_title="CoGym", layout="wide")
st.title("CoGym — AI Training Copilot")

# --- Log Workout ---
st.header("Log Workout")
workout_text = st.text_area(
    "Describe your workout in natural language",
    placeholder="e.g. Today I did bench press 4x8 at 80kg RPE 8, then squats 3x5 at 120kg",
    height=120,
)

if st.button("Log Workout"):
    if not workout_text.strip():
        st.warning("Please enter a workout description.")
    else:
        with st.spinner("Parsing workout with LLM..."):
            try:
                resp = requests.post(
                    f"{API_BASE}/workouts",
                    json={"text": workout_text},
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json()
                st.success(f"Workout logged for {data['date']}!")
                for ex in data["exercises"]:
                    rpe_str = f" @ RPE {ex['rpe']}" if ex.get("rpe") else ""
                    st.write(
                        f"- **{ex['name']}**: {ex['sets']}x{ex['reps']} @ {ex['weight']}kg{rpe_str}"
                    )
            except requests.exceptions.ConnectionError:
                st.error("Cannot connect to API. Is the backend running?")
            except requests.exceptions.HTTPError as e:
                st.error(f"Error: {e.response.text}")

st.divider()

# --- Workout History ---
st.header("Workout History")
try:
    resp = requests.get(f"{API_BASE}/workouts", timeout=10)
    resp.raise_for_status()
    workouts = resp.json()

    if workouts:
        for w in workouts:
            with st.expander(f"Workout on {w['date']} (ID: {w['id']})"):
                if w.get("raw_input"):
                    st.caption(f"Original: {w['raw_input']}")
                for ex in w["exercises"]:
                    rpe_str = f" @ RPE {ex['rpe']}" if ex.get("rpe") else ""
                    st.write(
                        f"- **{ex['name']}**: {ex['sets']}x{ex['reps']} @ {ex['weight']}kg{rpe_str}"
                    )
    else:
        st.info("No workouts logged yet. Log your first workout above!")
except requests.exceptions.ConnectionError:
    st.warning("Cannot connect to API. Is the backend running?")

st.divider()

# --- Charts ---
st.header("Progress Charts")

try:
    names_resp = requests.get(f"{API_BASE}/exercises/names", timeout=10)
    names_resp.raise_for_status()
    exercise_names = names_resp.json()

    if exercise_names:
        selected_exercise = st.selectbox("Select exercise", exercise_names)

        metrics_resp = requests.get(f"{API_BASE}/metrics/{selected_exercise}", timeout=10)
        metrics_resp.raise_for_status()
        metrics = metrics_resp.json()

        if metrics:
            df = pd.DataFrame(metrics)
            df["date"] = pd.to_datetime(df["date"])

            col1, col2 = st.columns(2)

            with col1:
                fig_e1rm = px.line(
                    df,
                    x="date",
                    y="estimated_1rm",
                    title=f"Estimated 1RM — {selected_exercise}",
                    markers=True,
                )
                fig_e1rm.update_layout(xaxis_title="Date", yaxis_title="e1RM (kg)")
                st.plotly_chart(fig_e1rm, use_container_width=True)

            with col2:
                fig_vol = px.bar(
                    df,
                    x="date",
                    y="total_volume",
                    title=f"Total Volume — {selected_exercise}",
                )
                fig_vol.update_layout(xaxis_title="Date", yaxis_title="Volume (kg)")
                st.plotly_chart(fig_vol, use_container_width=True)
        else:
            st.info("No metrics available for this exercise yet.")
    else:
        st.info("No exercises logged yet. Log a workout to see charts!")
except requests.exceptions.ConnectionError:
    st.warning("Cannot connect to API. Is the backend running?")

st.divider()

# --- Suggest Next Workout ---
st.header("AI Workout Suggestion")

if st.button("Suggest Next Workout"):
    with st.spinner("Generating suggestion..."):
        try:
            resp = requests.post(f"{API_BASE}/suggest", timeout=60)
            resp.raise_for_status()
            suggestion = resp.json()

            st.subheader("Suggested Workout")
            st.write(f"**Reasoning:** {suggestion['overall_reasoning']}")

            for ex in suggestion["exercises"]:
                reasoning = f" — _{ex['reasoning']}_" if ex.get("reasoning") else ""
                st.write(
                    f"- **{ex['name']}**: {ex['sets']}x{ex['reps']} @ {ex['weight']}kg{reasoning}"
                )
        except requests.exceptions.ConnectionError:
            st.error("Cannot connect to API. Is the backend running?")
        except requests.exceptions.HTTPError as e:
            st.error(f"Error: {e.response.text}")
