"""CoGym V2 — AI Training Copilot. Dashboard-first design with dark gym-bro theme."""

import pathlib

import streamlit as st

st.set_page_config(
    page_title="CoGym — AI Training Copilot",
    page_icon="🏋️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def inject_css():
    """Load and inject the custom CSS."""
    css_path = pathlib.Path(__file__).parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


inject_css()

# --- Header ---
st.markdown(
    """
    <div class="hero-header">
        <h1>COGYM</h1>
        <div class="tagline">AI TRAINING COPILOT</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Sidebar: Seed Data + Log Workout ---
with st.sidebar:
    st.markdown("### Quick Actions")

    if st.button("Load Example Data", key="seed_btn", use_container_width=True):
        from frontend.components import api_client

        with st.spinner("Seeding data..."):
            result = api_client.seed_data()
            if result:
                st.success(result.get("detail", "Data loaded!"))
                st.rerun()
            else:
                st.warning("Data may already be loaded.")

    st.markdown("---")
    st.markdown("### Log Workout (NL)")
    workout_text = st.text_area(
        "Describe your workout",
        placeholder="e.g. Bench press 4x8 at 80kg RPE 8, squats 3x5 at 120kg",
        height=100,
        key="nl_workout_input",
    )
    if st.button("Log Workout", key="log_btn", use_container_width=True):
        if workout_text.strip():
            from frontend.components import api_client

            with st.spinner("Parsing workout with AI..."):
                result = api_client.log_workout(workout_text)
                if result:
                    st.success(f"Logged for {result['date']}!")
                    st.rerun()
        else:
            st.warning("Enter a workout description.")

    st.markdown("---")
    st.markdown("### AI Suggestion")
    if st.button("Suggest Next Workout", key="suggest_btn", use_container_width=True):
        from frontend.components import api_client

        with st.spinner("Generating suggestion..."):
            result = api_client.suggest_workout()
            if result:
                st.markdown(f"**{result.get('overall_reasoning', '')}**")
                for ex in result.get("exercises", []):
                    reasoning = f" — _{ex.get('reasoning', '')}_" if ex.get("reasoning") else ""
                    st.write(
                        f"- **{ex['name']}**: {ex['sets']}x{ex['reps']} @ {ex['weight']}kg{reasoning}"
                    )

# --- Main Content Tabs ---
tab_dashboard, tab_stats = st.tabs(["DASHBOARD", "STATS"])

with tab_dashboard:
    from frontend.components.dashboard import render_dashboard

    render_dashboard()

with tab_stats:
    from frontend.components.stats import render_stats

    render_stats()

# --- Chat Widget (floats globally, outside tabs) ---
from frontend.components.chat_widget import render_chat_widget  # noqa: E402

render_chat_widget()
