"""Floating chat widget using streamlit-float."""

import streamlit as st
from streamlit_float import float_css_helper, float_init

from frontend.components import api_client

GREETING = "Hey! I'm your CoGym AI Coach. Ask me anything about training, nutrition, or recovery. I can see your recent workouts and give personalized advice. Let's get after it!"


def render_chat_widget():
    """Render a floating chat widget in the bottom-right corner."""
    float_init()

    # Initialize chat state
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = [{"role": "assistant", "content": GREETING}]
    if "chat_open" not in st.session_state:
        st.session_state.chat_open = False
    if "chat_processing" not in st.session_state:
        st.session_state.chat_processing = False

    # Toggle button
    button_container = st.container()
    with button_container:
        if st.button(
            "💬 AI Coach" if not st.session_state.chat_open else "✕ Close",
            key="chat_toggle",
        ):
            st.session_state.chat_open = not st.session_state.chat_open
            st.rerun()

    button_css = float_css_helper(
        bottom="2rem",
        right="2rem",
        css="""
            border-radius: 28px;
            background-color: #00FF87;
            color: #0E1117;
            font-weight: 600;
            padding: 0.5rem 1.2rem;
            box-shadow: 0 4px 20px rgba(0, 255, 135, 0.3);
            z-index: 9999;
        """,
    )
    button_container.float(button_css)

    if st.session_state.chat_open:
        _render_chat_panel()


def _render_chat_panel():
    """Render the chat panel as a floating container."""
    chat_container = st.container()
    with chat_container:
        st.markdown(
            "<div style='background:#1A1D23; border:1px solid #00FF87; border-radius:12px; "
            "padding:0.5rem; box-shadow:0 4px 30px rgba(0,255,135,0.1);'>"
            "<h4 style='color:#00FF87; margin:0 0 0.5rem 0; font-family:Oswald; "
            "text-transform:uppercase; letter-spacing:2px; font-size:0.9rem;'>"
            "CoGym AI Coach</h4></div>",
            unsafe_allow_html=True,
        )

        # Display ALL messages from session state (this keeps order correct)
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # Show spinner if processing
        if st.session_state.chat_processing:
            with st.chat_message("assistant"):
                st.markdown("_Thinking..._")

        # Chat input — always rendered AFTER messages
        if prompt := st.chat_input("Ask your coach...", key="chat_input"):
            # Add user message to state
            st.session_state.chat_messages.append({"role": "user", "content": prompt})
            st.session_state.chat_processing = True

            # Build history for API (exclude greeting & current message)
            history = [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.chat_messages[1:-1]
            ]
            result = api_client.send_chat_message(prompt, history)

            if result:
                reply = result.get("reply", "Sorry, I couldn't process that. Try again!")
                action = result.get("action_taken")
                if action and action.startswith("workout_logged"):
                    reply = "✅ " + reply
            else:
                reply = "Couldn't connect to the AI coach. Is the backend running?"

            st.session_state.chat_messages.append({"role": "assistant", "content": reply})
            st.session_state.chat_processing = False
            st.rerun()

    chat_css = float_css_helper(
        bottom="5rem",
        right="2rem",
        width="380px",
        max_height="500px",
        overflow_y="auto",
        css="""
            background-color: #1A1D23;
            border: 1px solid #2A2D35;
            border-radius: 12px;
            padding: 1rem;
            z-index: 9998;
            box-shadow: 0 4px 30px rgba(0, 0, 0, 0.4);
        """,
    )
    chat_container.float(chat_css)
