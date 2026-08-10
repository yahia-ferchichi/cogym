"""Stats tab: e1RM progression, volume charts, PR board, muscle distribution."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from frontend.components import api_client
from frontend.components.muscle_map import get_muscle_groups

CHART_COLORS = ["#00FF87", "#FF6B35", "#00D4FF", "#FFD700", "#FF4081", "#7C4DFF"]


def render_stats():
    """Render the complete stats tab."""
    exercise_names = api_client.list_exercise_names() or []

    if not exercise_names:
        st.info("No exercises logged yet. Log some workouts to see your stats!")
        st.markdown("---")
        st.subheader("Bodyweight Trend")
        _render_bodyweight_trend()
        return

    # e1RM Progression + Volume Over Time
    st.subheader("Progression Charts")

    selected = st.selectbox(
        "Select exercise",
        exercise_names,
        format_func=lambda x: x.title(),
        key="stats_exercise_select",
    )

    if selected:
        metrics = api_client.get_metrics(selected)
        if metrics:
            df = pd.DataFrame(metrics)
            df["date"] = pd.to_datetime(df["date"])

            col1, col2 = st.columns(2)

            with col1:
                fig_e1rm = px.line(
                    df,
                    x="date",
                    y="estimated_1rm",
                    title=f"Estimated 1RM — {selected.title()}",
                    markers=True,
                    color_discrete_sequence=["#00FF87"],
                )
                fig_e1rm.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#FAFAFA", family="Inter"),
                    xaxis_title="Date",
                    yaxis_title="e1RM (kg)",
                    height=350,
                )
                st.plotly_chart(fig_e1rm, use_container_width=True)

            with col2:
                fig_vol = px.bar(
                    df,
                    x="date",
                    y="total_volume",
                    title=f"Total Volume — {selected.title()}",
                    color_discrete_sequence=["#FF6B35"],
                )
                fig_vol.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#FAFAFA", family="Inter"),
                    xaxis_title="Date",
                    yaxis_title="Volume (kg)",
                    height=350,
                )
                st.plotly_chart(fig_vol, use_container_width=True)
        else:
            st.info("No metrics available for this exercise yet.")

    st.markdown("---")

    # Bodyweight trend
    st.subheader("Bodyweight Trend")
    _render_bodyweight_trend()

    st.markdown("---")

    # Personal Records Board
    st.subheader("Personal Records")
    _render_pr_board(exercise_names)

    st.markdown("---")

    # Muscle Group Distribution
    st.subheader("Muscle Group Distribution")
    _render_muscle_distribution()

    st.markdown("---")

    # Achievements gallery
    st.subheader("Achievements")
    _render_achievements()


def _render_bodyweight_trend():
    """Plot the bodyweight trend with a 7-entry moving average."""
    data = api_client.list_bodyweight() or []
    profile = api_client.get_profile() or {}
    units = profile.get("units", "kg")

    if len(data) < 1:
        st.info("Log your bodyweight in the sidebar to track your trend over time. "
                "Daily weight bounces around — the moving average shows the real direction.")
        return

    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    factor = 2.2046226 if units == "lb" else 1.0
    df["weight"] = df["weight_kg"] * factor
    df = df.sort_values("date")
    df["avg"] = df["weight"].rolling(window=7, min_periods=1).mean()

    latest = df["weight"].iloc[-1]
    delta = None
    if len(df) > 1:
        delta = latest - df["weight"].iloc[0]
    c1, c2 = st.columns([1, 3])
    with c1:
        st.metric(
            f"Current ({units})",
            f"{latest:.1f}",
            delta=f"{delta:+.1f} {units}" if delta is not None else None,
            delta_color="off",
        )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"], y=df["weight"], mode="markers", name="Logged",
            marker=dict(color="#00D4FF", size=6, opacity=0.6),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"], y=df["avg"], mode="lines", name="7-day avg",
            line=dict(color="#00FF87", width=3),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#FAFAFA", family="Inter"),
        xaxis_title="Date",
        yaxis_title=f"Weight ({units})",
        height=320,
        margin=dict(t=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_achievements():
    """Show all achievements, dimming the locked ones to give a goal to chase."""
    all_ach = api_client.all_achievements() or []
    if not all_ach:
        st.info("Log workouts to start unlocking achievements!")
        return

    unlocked = sum(1 for a in all_ach if a.get("unlocked"))
    st.caption(f"{unlocked} of {len(all_ach)} unlocked")

    cols = st.columns(4)
    for i, a in enumerate(all_ach):
        with cols[i % 4]:
            opacity = "1.0" if a.get("unlocked") else "0.32"
            lock = "" if a.get("unlocked") else " 🔒"
            st.markdown(
                f"""<div class="badge-card" style="opacity:{opacity}">
                    <div class="badge-icon">{a['icon']}</div>
                    <div class="badge-title">{a['title']}{lock}</div>
                    <div class="badge-desc">{a['description']}</div>
                </div>""",
                unsafe_allow_html=True,
            )


def _render_pr_board(exercise_names: list[str]):
    """Render a styled PR board showing all-time best e1RM per exercise."""
    pr_data = []
    for name in exercise_names:
        metrics = api_client.get_metrics(name)
        if metrics:
            best = max(metrics, key=lambda m: m.get("estimated_1rm") or 0)
            if best.get("estimated_1rm"):
                pr_data.append(
                    {
                        "Exercise": name.title(),
                        "Best e1RM (kg)": f"{best['estimated_1rm']:.1f}",
                        "Date": best["date"],
                    }
                )

    if pr_data:
        df = pd.DataFrame(pr_data)
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Exercise": st.column_config.TextColumn("Exercise", width="medium"),
                "Best e1RM (kg)": st.column_config.TextColumn("Best e1RM (kg)", width="small"),
                "Date": st.column_config.TextColumn("Date", width="small"),
            },
        )
    else:
        st.info("No personal records yet. Start lifting!")


def _render_muscle_distribution():
    """Render muscle group distribution as a radar/pie chart."""
    workouts = api_client.list_workouts() or []

    muscle_sets: dict[str, int] = {}
    for w in workouts:
        for ex in w.get("exercises", []):
            groups = get_muscle_groups(ex["name"])
            for g in groups:
                muscle_sets[g] = muscle_sets.get(g, 0) + ex["sets"]

    if not muscle_sets:
        st.info("No workout data to analyze.")
        return

    # Radar chart
    categories = list(muscle_sets.keys())
    values = list(muscle_sets.values())
    # Close the radar
    categories_closed = categories + [categories[0]]
    values_closed = values + [values[0]]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=values_closed,
            theta=[c.title() for c in categories_closed],
            fill="toself",
            fillcolor="rgba(0, 255, 135, 0.15)",
            line=dict(color="#00FF87", width=2),
            marker=dict(color="#00FF87", size=6),
        )
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#FAFAFA", family="Inter"),
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(
                visible=True,
                gridcolor="#2A2D35",
                linecolor="#2A2D35",
            ),
            angularaxis=dict(
                gridcolor="#2A2D35",
                linecolor="#2A2D35",
            ),
        ),
        showlegend=False,
        height=400,
    )

    st.plotly_chart(fig, use_container_width=True)
