"""Profile settings and the Pro upgrade screen."""

import streamlit as st

from frontend.components import api_client
from frontend.components.onboarding import EQUIPMENT, GOALS, LEVELS, STYLES

PRO_FEATURES = [
    ("🧠", "Unlimited AI coaching", "Ask your coach anything, anytime — no daily caps."),
    ("📅", "Adaptive program generation", "Multi-week periodized plans that auto-adjust to your progress."),
    ("📊", "Advanced analytics", "Per-muscle volume landmarks, fatigue management, plateau alerts."),
    ("⚖️", "Body & nutrition tracking", "Log bodyweight, photos, and macros alongside training."),
    ("🎯", "Smart deloads & PR prediction", "Know when to back off and when a PR is on the table."),
    ("📤", "Export & integrations", "CSV/Apple Health export and priority new features."),
]


def render_settings():
    profile = api_client.get_profile() or {}
    st.subheader("Your Profile")

    with st.form("settings_form"):
        name = st.text_input("Name", value=profile.get("name", ""))
        col1, col2 = st.columns(2)
        with col1:
            goal = st.selectbox(
                "Goal",
                options=list(GOALS.keys()),
                index=list(GOALS.keys()).index(profile.get("goal", "general_fitness"))
                if profile.get("goal") in GOALS
                else 3,
                format_func=lambda k: f"{GOALS[k][0]} {GOALS[k][1]}",
            )
            experience = st.selectbox(
                "Experience",
                options=list(LEVELS.keys()),
                index=list(LEVELS.keys()).index(profile.get("experience_level", "beginner"))
                if profile.get("experience_level") in LEVELS
                else 0,
                format_func=lambda k: LEVELS[k],
            )
            units = st.radio(
                "Units", ["kg", "lb"], horizontal=True,
                index=0 if profile.get("units", "kg") == "kg" else 1,
            )
        with col2:
            style = st.selectbox(
                "Split",
                options=list(STYLES.keys()),
                index=list(STYLES.keys()).index(profile.get("preferred_style", "full_body"))
                if profile.get("preferred_style") in STYLES
                else 0,
                format_func=lambda k: STYLES[k],
            )
            frequency = st.slider(
                "Days per week", 1, 7, int(profile.get("training_frequency", 3))
            )

        st.markdown("**Equipment**")
        cols = st.columns(3)
        current_equip = set(profile.get("equipment", ["bodyweight"]))
        selected = []
        for i, item in enumerate(EQUIPMENT):
            with cols[i % 3]:
                if st.checkbox(item.title(), value=item in current_equip, key=f"set_equip_{item}"):
                    selected.append(item)

        if st.form_submit_button("Save Profile", type="primary"):
            if not selected:
                selected = ["bodyweight"]
            updates = {
                "name": name.strip(),
                "goal": goal,
                "experience_level": experience,
                "training_frequency": int(frequency),
                "equipment": selected,
                "preferred_style": style,
                "units": units,
            }
            result = api_client.update_profile(updates)
            if result:
                st.session_state.profile = result
                st.success("Profile updated! Your coach will adapt your next plan.")
                st.rerun()


def render_premium():
    profile = api_client.get_profile() or {}
    is_premium = profile.get("is_premium", False)

    st.markdown(
        """
        <div class="hero-header">
            <h1>COGYM PRO</h1>
            <div class="tagline">YOUR COACH, UNLIMITED</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if is_premium:
        st.success("✨ You're on CoGym Pro. Thanks for supporting the gains!")

    st.markdown("Free CoGym is yours forever — log workouts, track metrics, get daily plans. "
                "**Pro** turns your coach up to 11:")

    cols = st.columns(2)
    for i, (icon, title, desc) in enumerate(PRO_FEATURES):
        with cols[i % 2]:
            st.markdown(
                f"""<div class="pro-feature">
                    <span class="pro-icon">{icon}</span>
                    <span class="pro-feature-title">{title}</span>
                    <div class="pro-feature-desc">{desc}</div>
                </div>""",
                unsafe_allow_html=True,
            )

    st.markdown("---")
    p1, p2 = st.columns(2)
    with p1:
        st.markdown(
            """<div class="price-card">
                <div class="price-tier">Monthly</div>
                <div class="price-amount">$9.99<span>/mo</span></div>
                <div class="price-note">Cancel anytime</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with p2:
        st.markdown(
            """<div class="price-card price-card-best">
                <div class="price-tier">Annual · Best value</div>
                <div class="price-amount">$59.99<span>/yr</span></div>
                <div class="price-note">Save 50% — under $5/mo</div>
            </div>""",
            unsafe_allow_html=True,
        )

    if not is_premium:
        st.markdown("")
        if st.button("⭐ Start 7-Day Free Trial", type="primary", use_container_width=True):
            # Payments not wired yet — this simulates the unlock for demo/dev.
            result = api_client.set_premium(True)
            if result:
                st.session_state.profile = result
                st.balloons()
                st.success("Welcome to Pro! (Demo mode — payments not yet integrated.)")
                st.rerun()
        st.caption("Payment processing is on the roadmap — see MONETIZATION_PLAN.md.")
    else:
        if st.button("Manage subscription (demo: turn off Pro)"):
            result = api_client.set_premium(False)
            if result:
                st.session_state.profile = result
                st.rerun()
