"""First-run onboarding — collects just enough to personalize coaching.

Kept to a single screen with smart defaults: every field has a sensible
pre-selection, so a user can finish in two taps. Low friction is the point —
research on activation shows each extra required step sheds users.
"""

import streamlit as st

from frontend.components import api_client

GOALS = {
    "build_muscle": ("💪", "Build muscle", "Hypertrophy-focused volume"),
    "lose_fat": ("🔥", "Lose fat", "Higher reps, metabolic work"),
    "get_stronger": ("🏋️", "Get stronger", "Heavy compounds, low reps"),
    "general_fitness": ("⚡", "General fitness", "Balanced & sustainable"),
}

LEVELS = {
    "beginner": "Beginner — under a year",
    "intermediate": "Intermediate — 1 to 3 years",
    "advanced": "Advanced — 3+ years",
}

STYLES = {
    "full_body": "Full body (great for 2–3 days/week)",
    "upper_lower": "Upper / Lower (good for 4 days/week)",
    "push_pull_legs": "Push / Pull / Legs (ideal for 5–6 days/week)",
}

EQUIPMENT = ["barbell", "dumbbell", "machine", "bodyweight", "kettlebell", "bands"]


def render_onboarding() -> bool:
    """Render the onboarding flow. Returns True once completed."""
    st.markdown(
        """
        <div class="hero-header">
            <h1>WELCOME TO COGYM</h1>
            <div class="tagline">LET'S BUILD YOUR PLAN — 30 SECONDS</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        "Your AI coach uses these answers to tell you **exactly what to do each day** "
        "and to adapt as you progress. You can change any of it later."
    )

    with st.form("onboarding_form"):
        name = st.text_input("What should we call you?", placeholder="e.g. Alex", max_chars=40)

        st.markdown("#### What's your main goal?")
        goal = st.radio(
            "Goal",
            options=list(GOALS.keys()),
            format_func=lambda k: f"{GOALS[k][0]}  {GOALS[k][1]} — {GOALS[k][2]}",
            label_visibility="collapsed",
        )

        col1, col2 = st.columns(2)
        with col1:
            experience = st.selectbox(
                "Experience level",
                options=list(LEVELS.keys()),
                format_func=lambda k: LEVELS[k],
            )
            frequency = st.slider("Days per week you want to train", 1, 7, 3)
        with col2:
            style = st.selectbox(
                "Training split",
                options=list(STYLES.keys()),
                format_func=lambda k: STYLES[k],
            )
            units = st.radio("Units", ["kg", "lb"], horizontal=True)

        st.markdown("#### What equipment do you have?")
        cols = st.columns(3)
        selected_equipment = []
        defaults = {"barbell", "dumbbell", "bodyweight"}
        for i, item in enumerate(EQUIPMENT):
            with cols[i % 3]:
                if st.checkbox(item.title(), value=item in defaults, key=f"equip_{item}"):
                    selected_equipment.append(item)

        submitted = st.form_submit_button(
            "🚀 Build My Plan", type="primary", use_container_width=True
        )

        if submitted:
            if not selected_equipment:
                selected_equipment = ["bodyweight"]
            payload = {
                "name": name.strip(),
                "goal": goal,
                "experience_level": experience,
                "training_frequency": int(frequency),
                "equipment": selected_equipment,
                "preferred_style": style,
                "units": units,
            }
            result = api_client.onboard(payload)
            if result:
                st.session_state.profile = result
                st.session_state.just_onboarded = True
                st.rerun()
            else:
                st.error("Couldn't save your profile. Is the backend running?")

    return False
