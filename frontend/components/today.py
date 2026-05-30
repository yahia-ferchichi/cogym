"""TODAY — the coach-first home screen. This is the new front door of CoGym.

It answers the only question that matters each morning: "what should I do today?"
— then reinforces the habit loop with streak, weekly-goal progress, an honest
weekly review, PR celebrations, and freshly-unlocked achievements.
"""

from __future__ import annotations

import streamlit as st

from frontend.components import api_client

KG_TO_LB = 2.2046226


def _fmt_weight(kg: float | None, units: str) -> str:
    if not kg:
        return "—"
    if units == "lb":
        return f"{kg * KG_TO_LB:.0f} lb"
    return f"{kg:g} kg"


def _readiness_badge(readiness: str) -> str:
    palette = {
        "fresh": ("#00FF87", "FRESH"),
        "ready": ("#00D4FF", "READY"),
        "fatigued": ("#FF6B35", "FATIGUED"),
        "rest": ("#FFD700", "RECOVER"),
    }
    color, label = palette.get(readiness, ("#888", readiness.upper()))
    return (
        f"<span style='background:{color}22;color:{color};border:1px solid {color};"
        f"padding:0.15rem 0.6rem;border-radius:999px;font-size:0.7rem;font-weight:700;"
        f"letter-spacing:1px;'>{label}</span>"
    )


def _celebrate(insights: dict):
    """Detect newly-unlocked achievements vs last seen and celebrate them."""
    current = api_client.list_achievements() or []
    current_keys = {a["key"] for a in current}
    seen = st.session_state.get("seen_achievement_keys")

    if seen is None:
        # First load this session — record baseline, don't spam old unlocks.
        st.session_state.seen_achievement_keys = current_keys
        if st.session_state.pop("just_onboarded", False):
            st.balloons()
        return

    new_keys = current_keys - seen
    if new_keys:
        st.session_state.seen_achievement_keys = current_keys
        new_achievements = [a for a in current if a["key"] in new_keys]
        st.balloons()
        for a in new_achievements:
            st.toast(f"{a['icon']} Achievement unlocked: {a['title']}!", icon="🏅")


def render_today():
    profile = st.session_state.get("profile") or api_client.get_profile() or {}
    units = profile.get("units", "kg")

    plan = api_client.coach_today()
    insights = api_client.coach_insights()

    if plan is None or insights is None:
        st.error("Couldn't reach your coach. Is the backend running?")
        return

    _celebrate(insights)

    # --- Coach hero card ---
    st.markdown(
        f"""
        <div class="coach-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <div class="coach-focus">{plan['focus']}</div>
                {_readiness_badge(plan['readiness'])}
            </div>
            <div class="coach-headline">{plan['headline']}</div>
            <div class="coach-subtitle">{plan['subtitle']}</div>
            <div class="coach-readiness">💡 {plan['readiness_note']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --- The plan ---
    if plan["exercises"]:
        st.markdown("#### Today's Session")
        for ex in plan["exercises"]:
            target = _fmt_weight(ex.get("target_weight"), units)
            note = ex.get("note") or ""
            st.markdown(
                f"""
                <div class="plan-row">
                    <div class="plan-name">{ex['name'].title()}</div>
                    <div class="plan-scheme">{ex['sets']} × {ex['reps']}</div>
                    <div class="plan-target">{target}</div>
                    <div class="plan-note">{note}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        c1, c2 = st.columns([1, 1])
        with c1:
            if st.button("✅ Start This Workout", type="primary", use_container_width=True):
                with st.spinner("Logging your session..."):
                    result = api_client.accept_plan()
                if result:
                    st.session_state.selected_date = result["date"]
                    st.toast("Session logged! Edit weights & reps in the Plan tab.", icon="✅")
                    st.rerun()
            st.caption("Logs the plan, then fine-tune weights/reps in **Plan**.")
        with c2:
            if st.button("🤖 Ask coach to adjust it", use_container_width=True):
                st.session_state.chat_open = True
                st.rerun()
    elif plan["already_trained"]:
        st.success("✅ Today's session is logged. Check **Progress** to see your gains.")
    else:
        st.info("🧘 Rest day. Recovery is when muscle is built — come back tomorrow fresh.")

    st.markdown("---")

    # --- Habit loop: streak + weekly goal ---
    _render_habit_row(insights)

    st.markdown("---")

    # --- Weekly review ---
    st.markdown("#### This Week with Your Coach")
    st.markdown(
        f"<div class='review-card'>{insights['weekly_review']}</div>",
        unsafe_allow_html=True,
    )

    if insights["prs_this_week"]:
        prs = " · ".join(p.title() for p in insights["prs_this_week"])
        st.markdown(
            f"<div class='pr-banner'>📈 New PRs this week: <b>{prs}</b></div>",
            unsafe_allow_html=True,
        )

    # --- Recent achievements ---
    _render_recent_achievements()

    # --- Premium nudge (honest, value-first) ---
    if not profile.get("is_premium"):
        _render_premium_nudge()


def _render_habit_row(insights: dict):
    c1, c2, c3 = st.columns(3)
    with c1:
        streak = insights["current_streak"]
        flame = "🔥" if streak > 0 else "💤"
        st.markdown(
            f"""<div class="habit-card">
                <div class="habit-big">{flame} {streak}</div>
                <div class="habit-label">Day Streak</div>
                <div class="habit-sub">Best: {insights['longest_streak']} days</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c2:
        done = insights["week_sessions"]
        goal = insights["weekly_goal"]
        pct = min(100, int(done / goal * 100)) if goal else 0
        st.markdown(
            f"""<div class="habit-card">
                <div class="habit-big">{done}/{goal}</div>
                <div class="habit-label">Weekly Goal</div>
                <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c3:
        trend = insights["volume_trend_pct"]
        if trend is None:
            trend_str, color = "—", "#888"
        elif trend >= 0:
            trend_str, color = f"▲ {trend:g}%", "#00FF87"
        else:
            trend_str, color = f"▼ {abs(trend):g}%", "#FF6B35"
        st.markdown(
            f"""<div class="habit-card">
                <div class="habit-big" style="color:{color}">{trend_str}</div>
                <div class="habit-label">Volume vs Last Week</div>
                <div class="habit-sub">{insights['week_volume']:,.0f} kg this week</div>
            </div>""",
            unsafe_allow_html=True,
        )


def _render_recent_achievements():
    achievements = api_client.list_achievements() or []
    if not achievements:
        return
    st.markdown("#### Recent Achievements")
    cols = st.columns(min(4, len(achievements)))
    for i, a in enumerate(achievements[:4]):
        with cols[i]:
            st.markdown(
                f"""<div class="badge-card">
                    <div class="badge-icon">{a['icon']}</div>
                    <div class="badge-title">{a['title']}</div>
                    <div class="badge-desc">{a['description']}</div>
                </div>""",
                unsafe_allow_html=True,
            )


def _render_premium_nudge():
    st.markdown(
        """
        <div class="premium-nudge">
            <div class="premium-title">⭐ CoGym Pro</div>
            <div class="premium-text">Unlimited AI coaching, adaptive periodization,
            advanced analytics & body-progress tracking. Your coach gets smarter.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("See what's in Pro", key="premium_today"):
        st.session_state.show_premium = True
        st.rerun()
