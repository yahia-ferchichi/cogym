"""CoGym — AI Fitness Coach. Coach-first experience: opens on "what do I do today?"."""

import pathlib

import streamlit as st

st.set_page_config(
    page_title="CoGym — Your AI Fitness Coach",
    page_icon="🏋️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def inject_css():
    css_path = pathlib.Path(__file__).parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


inject_css()

from frontend.components import api_client  # noqa: E402


def _load_profile() -> dict | None:
    if "profile" not in st.session_state:
        st.session_state.profile = api_client.get_profile()
    return st.session_state.profile


profile = _load_profile()

# --- Onboarding gate ---------------------------------------------------------
if profile is None:
    st.error("Cannot reach the backend. Start it with: `uv run uvicorn app.main:app --reload`")
    st.stop()

if not profile.get("onboarded"):
    from frontend.components.onboarding import render_onboarding

    render_onboarding()
    st.stop()

# --- Premium screen (full takeover when opened) ------------------------------
if st.session_state.get("show_premium"):
    from frontend.components.settings import render_premium

    if st.button("← Back"):
        st.session_state.show_premium = False
        st.rerun()
    render_premium()
    st.stop()

# --- Header ------------------------------------------------------------------
name = profile.get("name", "").strip()
st.markdown(
    f"""
    <div class="hero-header">
        <div style="display:flex;justify-content:space-between;align-items:flex-end;">
            <div>
                <h1>COGYM</h1>
                <div class="tagline">YOUR AI FITNESS COACH</div>
            </div>
            <div class="header-badges">
                {'<span class="pro-badge">PRO</span>' if profile.get('is_premium') else ''}
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Sidebar: quick actions --------------------------------------------------
with st.sidebar:
    st.markdown(f"### {('Hey ' + name) if name else 'Welcome'} 👋")
    st.caption("Quick actions")

    st.markdown("#### ⚡ Quick Log")
    workout_text = st.text_area(
        "Describe your workout",
        placeholder="e.g. Bench 4x8 at 80kg RPE 8, squats 3x5 at 120kg",
        height=90,
        key="nl_workout_input",
        label_visibility="collapsed",
    )
    if st.button("Log it", key="log_btn", use_container_width=True):
        if workout_text.strip():
            with st.spinner("Parsing with AI..."):
                result = api_client.log_workout(workout_text)
                if result:
                    st.success(f"Logged for {result['date']}!")
                    st.rerun()
        else:
            st.warning("Enter a workout first.")

    st.markdown("---")
    st.markdown("#### ⚖️ Today's Bodyweight")
    _units = profile.get("units", "kg")
    _latest = api_client.latest_bodyweight()
    _default = 75.0
    if _latest:
        _default = _latest["weight_kg"] * (2.2046226 if _units == "lb" else 1.0)
    bw = st.number_input(
        f"Weight ({_units})",
        min_value=0.0,
        max_value=600.0,
        value=round(float(_default), 1),
        step=0.1,
        key="bw_input",
        label_visibility="collapsed",
    )
    if st.button("Log weight", key="bw_btn", use_container_width=True) and bw > 0:
        weight_kg = bw / 2.2046226 if _units == "lb" else bw
        if api_client.log_bodyweight(round(weight_kg, 2)):
            st.success("Weight logged! 📈")
            st.rerun()

    st.markdown("---")
    if not st.session_state.get("_has_data_checked"):
        st.markdown("#### 🌱 New here?")
        if st.button("Load Example Data", key="seed_btn", use_container_width=True):
            with st.spinner("Loading 3 weeks of sample training..."):
                result = api_client.seed_data()
                if result:
                    st.success(result.get("detail", "Loaded!"))
                    st.rerun()

    st.markdown("---")
    st.markdown("#### ⚙️ Settings")
    with st.expander("Edit profile"):
        from frontend.components.settings import render_settings

        render_settings()

    if not profile.get("is_premium") and st.button(
        "⭐ Upgrade to Pro", key="sidebar_pro", use_container_width=True
    ):
        st.session_state.show_premium = True
        st.rerun()

# --- Main navigation ---------------------------------------------------------
tab_today, tab_plan, tab_progress = st.tabs(["🏠 TODAY", "📅 PLAN", "📊 PROGRESS"])

with tab_today:
    from frontend.components.today import render_today

    render_today()

with tab_plan:
    from frontend.components.dashboard import render_dashboard

    render_dashboard()

with tab_progress:
    from frontend.components.stats import render_stats

    render_stats()

# --- Floating AI Coach chat --------------------------------------------------
from frontend.components.chat_widget import render_chat_widget  # noqa: E402

render_chat_widget()
