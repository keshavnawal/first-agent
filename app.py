"""The web page. Run locally with: streamlit run app.py"""
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import groq
import streamlit as st

from agent import DEFAULT_MODEL, run_agent
from media import find_place
from plan import SLOTS, as_text, label, map_link, weather_for

SLOT_ICONS = {"morning": "🌅", "afternoon": "☀️", "evening": "🌙"}
CHANGES = {
    "😌 More relaxed": "Make the plan more relaxed.",
    "💸 Cheaper": "Make the plan cheaper.",
    "🌧️ Rainy day": "Give me a version that works if it rains.",
    "🍛 More food": "Add more local food experiences.",
}


def setting(name: str, default: str = "") -> str:
    """Read from the environment first, then Streamlit's secrets."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:
        return default


def photos_for(plan: dict) -> dict:
    """One lookup per place plus the city, kept with the message so reruns don't repeat them."""
    city = plan["city"]
    names = list(dict.fromkeys([city] + [day[s]["place"] for day in plan["days"] for s in SLOTS]))
    with ThreadPoolExecutor(max_workers=2) as pool:  # Wikipedia limits bursts
        return dict(zip(names, pool.map(lambda n: find_place(n, "" if n == city else city), names)))


def show_plan(message: dict) -> None:
    plan, city = message["plan"], message["plan"]["city"]
    hero = message["photos"].get(city, {})
    if hero.get("image"):
        st.image(hero["image"], width="stretch")
        st.caption(f"Photo: [Wikipedia]({hero['page']})")
    count = len(plan["days"])
    st.subheader(f"{count} day{'s' if count > 1 else ''} in {city}")
    st.write(plan["summary"])

    points = []
    for number, (tab, day) in enumerate(
        zip(st.tabs([f"Day {n}" for n in range(1, len(plan["days"]) + 1)]), plan["days"]), start=1
    ):
        with tab:
            st.markdown(f"#### {day['title']}")
            weather = weather_for(day["date"], message["weather"])
            st.caption(f"{label(day['date'])} · " + (f"🌡️ {weather}" if weather else "⚠️ No live forecast"))
            for column, slot in zip(st.columns(len(SLOTS)), SLOTS):
                stop = day[slot]
                found = message["photos"].get(stop["place"], {})
                with column, st.container(border=True):
                    st.caption(f"{SLOT_ICONS[slot]} {slot.title()}")
                    if found.get("image"):
                        st.image(found["image"], width="stretch")
                    st.markdown(f"**{stop['place']}**")
                    st.write(stop["note"])
                    links = f"[📍 Open in Maps]({map_link(stop['place'], city)})"
                    if found.get("page"):
                        links += f" · [About]({found['page']})"
                    st.markdown(links)
                if "lat" in found:
                    points.append({"lat": found["lat"], "lon": found["lon"]})
            st.info(f"🍽️ Try: **{day['food']}**")

    if len(points) > 1:
        st.markdown("##### Your trip on the map")
        st.map(points, size=120)
    st.caption("Photos come from Wikipedia when available. Check every place in Maps before you go.")


st.set_page_config(page_title="Weekend Trip Planner", page_icon="🧳", layout="centered")
st.image("assets/banner.svg", width="stretch")
st.title("🧳 Weekend Trip Planner")
st.caption("A weather-aware plan in about a minute. AI can be wrong, so check places before you go.")

api_key = setting("GROQ_API_KEY")
if not api_key:
    st.info("Almost ready: add GROQ_API_KEY in the app's Secrets settings.")
    st.stop()

history = st.session_state.setdefault("history", [])
prompt = None

with st.expander("Plan a new trip", expanded=not history):
    with st.form("trip"):
        city = st.text_input("Where to?", placeholder="Jaipur, Udaipur, Rishikesh...", max_chars=60)
        left, right = st.columns(2)
        next_friday = date.today() + timedelta(days=(4 - date.today().weekday()) % 7 or 7)
        start = left.date_input("Start date", next_friday, min_value=date.today())
        length = right.slider("Days", 1, 5, 3)
        interests = st.pills(
            "What do you enjoy?", ["Food", "Heritage", "Nature", "Adventure", "Shopping", "Spiritual"],
            selection_mode="multi",
        )
        budget = left.radio("Budget", ["Saver", "Comfort", "Premium"], index=1)
        pace = right.radio("Pace", ["Relaxed", "Balanced", "Packed"], index=1)
        if st.form_submit_button("✨ Plan my trip", type="primary", width="stretch"):
            if city.strip():
                history.clear()
                prompt = (
                    f"Plan a {length}-day trip to {city.strip()} starting {start:%a %d %b %Y}. "
                    f"Interests: {', '.join(interests) or 'general sightseeing'}. "
                    f"Budget: {budget}. Pace: {pace}."
                )
            else:
                st.warning("Tell me where you want to go.")

latest_plan = max((i for i, m in enumerate(history) if m.get("plan")), default=None)
for index, message in enumerate(history):
    if message["role"] == "user":
        st.chat_message("user").markdown(message["content"])
    elif index == latest_plan:
        show_plan(message)
    else:
        st.chat_message("assistant").markdown(message["content"])

if latest_plan is not None:
    for column, (name, request) in zip(st.columns(len(CHANGES)), CHANGES.items()):
        if column.button(name, width="stretch"):
            prompt = request

typed = st.chat_input("Or just type: 2 days in Goa, or 'swap day 2 evening'", max_chars=500)
prompt = typed or prompt

if prompt:
    history.append({"role": "user", "content": prompt})
    try:
        with st.spinner("Checking the weather and building your plan..."):
            client = groq.Groq(api_key=api_key)
            result = run_agent(client, history, setting("GROQ_MODEL", DEFAULT_MODEL))
            reply = {"role": "assistant", "content": result["text"], "plan": result["plan"]}
            if result["plan"]:
                # A follow-up may not fetch weather again, so keep what we already have.
                earlier = history[latest_plan]["weather"] if latest_plan is not None else []
                reply["weather"] = result["weather"] + earlier
                reply["content"] = as_text(result["plan"])
                reply["photos"] = photos_for(result["plan"])
    except groq.RateLimitError:
        reply = {"role": "assistant", "content": "The free limit is used up for now. Please wait a minute and try again."}
    except groq.AuthenticationError:
        reply = {"role": "assistant", "content": "The Groq key was rejected. Check GROQ_API_KEY in the app's secrets."}
    except groq.APIError:
        logging.exception("Groq request failed")
        reply = {"role": "assistant", "content": "Something went wrong reaching the model. Please try again."}
    history.append(reply)
    st.rerun()
