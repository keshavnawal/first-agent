"""The web page. Run locally with: streamlit run app.py"""
import logging
import os

import groq
import streamlit as st

from agent import DEFAULT_MODEL, run_agent


def setting(name: str, default: str = "") -> str:
    """Read from the environment first, then Streamlit's secrets."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:
        return default


st.set_page_config(page_title="Travel Planner", page_icon="🧳")
st.title("🧳 Travel Planner")
st.caption("Tell me where and when. AI can get places and timings wrong, so check before you go.")

api_key = setting("GROQ_API_KEY")
if not api_key:
    st.info("Almost ready: add GROQ_API_KEY in the app's Secrets settings.")
    st.stop()

history = st.session_state.setdefault("history", [])
for message in history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("note"):
            st.caption(message["note"])

prompt = st.chat_input("e.g. 3 days in Jaipur this weekend, I love food and forts", max_chars=1000)
if prompt:
    history.append({"role": "user", "content": prompt})
    st.chat_message("user").markdown(prompt)
    with st.chat_message("assistant"):
        used = []
        try:
            with st.spinner("Checking the weather and planning..."):
                client = groq.Groq(api_key=api_key)
                answer = run_agent(client, history, setting("GROQ_MODEL", DEFAULT_MODEL), used)
        except groq.RateLimitError:
            answer = "The free limit is used up for now. Please wait a minute and try again."
        except groq.AuthenticationError:
            answer = "The Groq key was rejected. Check GROQ_API_KEY in the app's secrets."
        except groq.APIError:
            logging.exception("Groq request failed")
            answer = "Something went wrong reaching the model. Please try again."
        st.markdown(answer)
        note = ""
        if used:
            live = any("forecast" in result for result in used)
            note = "✅ Live forecast checked" if live else "⚠️ Live forecast unavailable, so weather is not confirmed"
            st.caption(note)
    history.append({"role": "assistant", "content": answer, "note": note})
