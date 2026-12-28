"""The web page. Run locally with: streamlit run app.py"""
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import quote

import groq
import streamlit as st

from agent import DEFAULT_MODEL, plain_plan, run_agent
from media import find_place
from plan import MAX_DAYS, SLOTS, as_text, end_date, escape, label, map_link, weather_for
from stays import STYLES, booking_search, find_stays, maps_search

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
    names = list(dict.fromkeys([city] + [day[s]["place"] for day in plan["days"] for s in SLOTS]))[:16]
    with ThreadPoolExecutor(max_workers=2) as pool:  # Wikipedia limits bursts
        return dict(zip(names, pool.map(lambda n: find_place(n, "" if n == city else city), names)))


def chosen(plan: dict, plan_id: int) -> list:
    """The stops as the user has them now, with any swaps applied."""
    days = []
    for number, day in enumerate(plan["days"]):
        stops = {}
        for slot in SLOTS:
            stop = day[slot]
            swapped = bool(stop["alt"]) and st.session_state.get(f"swap-{plan_id}-{number}-{slot}", False)
            stops[slot] = {"place": stop["alt"], "note": "Your swapped-in choice"} if swapped else stop
        days.append(stops)
    return days


def show_day(message: dict, plan_id: int, number: int, day: dict, stops: dict) -> None:
    city = message["plan"]["city"]
    st.markdown(f"#### {escape(day['title'])}")
    weather = weather_for(day["date"], message["weather"])
    st.caption(f"{label(day['date'])} · " + (f"🌡️ {weather}" if weather else "⚠️ No live forecast"))
    for column, slot in zip(st.columns(len(SLOTS)), SLOTS):
        stop = stops[slot]
        name = stop["place"]
        # Only swapped-in places are looked up here; the rest were fetched with the plan.
        if name != day[slot]["place"] and name not in message["photos"]:
            message["photos"][name] = find_place(name, city)
        found = message["photos"].get(name, {})
        with column, st.container(border=True):
            st.caption(f"{SLOT_ICONS[slot]} {slot.title()}")
            if found.get("image"):
                st.image(found["image"], width="stretch")
            st.markdown(f"**{escape(name)}**")
            st.write(escape(stop["note"]))
            links = f"[📍 Open in Maps]({map_link(name, city)})"
            if found.get("page"):
                links += f" · [About]({found['page']})"
            st.markdown(links)
            if day[slot]["alt"]:
                st.toggle(f"Swap: {escape(day[slot]['alt'])}", key=f"swap-{plan_id}-{number}-{slot}")
    st.info(f"🍽️ Try: **{escape(day['food'])}**")


def show_links(trip: dict) -> None:
    """Built from the form alone, so these work even when the model or a free service fails."""
    city = trip["city"]
    st.markdown(f"##### 🔗 Quick links for {escape(city)}")
    links = [("🍽️ Local food", maps_search("best local food", city)),
             ("📸 Things to do", maps_search("top things to do", city))]
    links += [(name, maps_search(words, city)) for name, words in STYLES.items()]
    links.append(("💳 Prices on Booking.com", booking_search(city, trip["checkin"], trip["checkout"])))
    for start in range(0, len(links), 3):
        for column, (name, url) in zip(st.columns(3), links[start:start + 3]):
            column.link_button(name, url, width="stretch")


def error_note(error) -> str:
    """A short code to report, without the account details Groq puts in its messages."""
    body = error.body if isinstance(getattr(error, "body", None), dict) else {}
    detail = body.get("error") if isinstance(body.get("error"), dict) else body
    parts = [getattr(error, "status_code", None), detail.get("code") or type(error).__name__]
    return " (error: " + " ".join(str(p) for p in parts if p) + ")"


def show_stays(message: dict, plan_id: int) -> None:
    plan = message["plan"]
    city = plan["city"]
    checkin, checkout = plan["days"][0]["date"], end_date(plan["days"][-1]["date"])

    st.markdown("##### Search by style")
    for column_set in (list(STYLES.items())[:3], list(STYLES.items())[3:]):
        for column, (name, words) in zip(st.columns(3), column_set):
            column.link_button(name, maps_search(words, city), width="stretch")
    st.link_button(f"💳 Compare live prices for {label(checkin)} on Booking.com",
                   booking_search(city, checkin, checkout), type="primary", width="stretch")

    st.markdown("##### Real places near the centre")
    if not message["stays"]:
        st.warning("The free map service didn't answer. The search buttons above still work.")
        return
    kind = st.pills("Type", list(message["stays"]), default=next(iter(message["stays"])), key=f"kind-{plan_id}")
    for stay in message["stays"].get(kind, []):
        stars = f" · {escape(stay['stars'])}★" if stay["stars"] else ""
        links = f"[📍 Map]({map_link(stay['name'], city)})"
        if stay["website"]:
            links += f" · [Website]({quote(stay['website'], safe=':/?&=%')})"
        with st.container(border=True):
            left, right = st.columns([3, 1], vertical_alignment="center")
            left.markdown(f"**{escape(stay['name'])}**{stars}  \n{links}")
            if right.button("Pick", key=f"pick-{plan_id}-{kind}-{stay['name']}", width="stretch"):
                message["stay"] = stay["name"]
                st.rerun()
    st.caption("From OpenStreetMap. Listing is not a recommendation; check reviews and prices before booking.")


def plan_as_file(message: dict, days: list) -> str:
    plan = message["plan"]
    lines = [f"# {plan['city']}", plan["summary"], ""]
    if message.get("stay"):
        lines += [f"Stay: {message['stay']}", ""]
    for day, stops in zip(plan["days"], days):
        lines.append(f"## {label(day['date'])}: {day['title']}")
        lines += [f"- {slot.title()}: {stops[slot]['place']}" for slot in SLOTS]
        lines += [f"- Try: {day['food']}", ""]
    return "\n".join(lines)


def show_plan(message: dict, plan_id: int) -> None:
    plan, city = message["plan"], message["plan"]["city"]
    days = chosen(plan, plan_id)
    hero = message["photos"].get(city, {})
    if hero.get("image"):
        st.image(hero["image"], width="stretch")
        st.caption(f"Photo: [Wikipedia]({hero['page']})")
    count = len(plan["days"])
    st.subheader(f"{count} day{'s' if count > 1 else ''} in {escape(city)}")
    st.write(escape(plan["summary"]))

    with st.container(border=True):
        st.markdown("**At a glance**")
        rows = ["| Day | 🌅 Morning | ☀️ Afternoon | 🌙 Evening |", "|---|---|---|---|"]
        for day, stops in zip(plan["days"], days):
            names = " | ".join(escape(stops[s]["place"]) for s in SLOTS)
            rows.append(f"| {label(day['date'])[:10]} | {names} |")
        st.markdown("\n".join(rows))
        st.markdown(f"🏨 **Stay:** {escape(message['stay']) if message.get('stay') else 'pick one in the Stay tab'}")

    plan_tab, stay_tab, map_tab = st.tabs(["🗓️ Day by day", "🏨 Stay", "🗺️ Map"])
    with plan_tab:
        tabs = st.tabs([f"Day {n}" for n in range(1, count + 1)])
        for number, (tab, day, stops) in enumerate(zip(tabs, plan["days"], days)):
            with tab:
                show_day(message, plan_id, number, day, stops)
    with stay_tab:
        show_stays(message, plan_id)
    with map_tab:
        found = [message["photos"].get(stops[s]["place"], {}) for stops in days for s in SLOTS]
        points = [{"lat": f["lat"], "lon": f["lon"]} for f in found if "lat" in f]
        if points:
            st.map(points, size=120)
        else:
            st.info("No locations found for the map. Use the Maps link on each stop.")

    st.download_button("⬇️ Save this plan", plan_as_file(message, days), file_name="trip-plan.txt", width="stretch")
    st.caption("Photos come from Wikipedia when available. Check every place in Maps before you go.")


st.set_page_config(page_title="Weekend Trip Planner", page_icon="🧳", layout="wide")
st.image("assets/banner.svg", width="stretch")
st.title("🧳 Weekend Trip Planner")
st.caption("A weather-aware plan in about a minute. AI can be wrong, so check places before you go.")

api_key = setting("GROQ_API_KEY")
if not api_key:
    st.info("Almost ready: add GROQ_API_KEY in the app's Secrets settings.")
    st.stop()

history = st.session_state.setdefault("history", [])
prompt = None
shown = None

with st.expander("Plan a new trip", expanded=not history):
    with st.form("trip"):
        city = st.text_input("Where to?", placeholder="Jaipur, Udaipur, Rishikesh...", max_chars=60)
        left, right = st.columns(2)
        next_friday = date.today() + timedelta(days=(4 - date.today().weekday()) % 7 or 7)
        start = left.date_input("Start date", next_friday, min_value=date.today())
        length = right.slider("Days", 1, MAX_DAYS, 3)
        interests = st.pills(
            "What do you enjoy?", ["Food", "Heritage", "Nature", "Adventure", "Shopping", "Spiritual"],
            selection_mode="multi",
        )
        budget = left.radio("Budget", ["Saver", "Comfort", "Premium"], index=1)
        pace = right.radio("Pace", ["Relaxed", "Balanced", "Packed"], index=1)
        if st.form_submit_button("✨ Plan my trip", type="primary", width="stretch"):
            if city.strip():
                history.clear()
                st.session_state["trip_info"] = {
                    "city": city.strip(), "checkin": start.isoformat(),
                    "checkout": (start + timedelta(days=length)).isoformat(),
                }
                shown = f"🧳 {length} days · {city.strip()} · {start:%a %d %b} · {', '.join(interests) or 'Sightseeing'} · {budget} · {pace}"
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
        st.chat_message("user").markdown(escape(message.get("shown", message["content"])))
    elif index == latest_plan:
        show_plan(message, index)
    else:
        st.chat_message("assistant").markdown(message["content"])

trip = st.session_state.get("trip_info")
if history and trip and latest_plan is None:
    show_links(trip)

if latest_plan is not None:
    for column, (name, request) in zip(st.columns(len(CHANGES)), CHANGES.items()):
        if column.button(name, width="stretch"):
            prompt, shown = request, name

typed = st.chat_input("Or just type: 2 days in Goa, or 'swap day 2 evening'", max_chars=500)
prompt = typed or prompt

if prompt:
    user_message = {"role": "user", "content": prompt}
    if shown and not typed:
        user_message["shown"] = shown
    history.append(user_message)
    model = setting("GROQ_MODEL", DEFAULT_MODEL)
    known_city = history[latest_plan]["plan"]["city"] if latest_plan is not None else ""
    if shown and not typed and st.session_state.get("trip_info"):
        known_city = known_city or st.session_state["trip_info"]["city"]
    try:
        with st.spinner("Checking the weather and building your plan..."):
            client = groq.Groq(api_key=api_key)
            try:
                # A typed message may name a new city, so let the model choose the tool then.
                result = run_agent(client, history, model, "" if typed else known_city)
            except groq.BadRequestError as error:
                logging.exception("Card plan failed, using a text plan")
                text = plain_plan(client, history, model) + "\n\n_Simple version" + error_note(error) + "_"
                result = {"text": text, "plan": None, "weather": []}
            reply = {"role": "assistant", "content": result["text"], "plan": result["plan"]}
            if result["plan"]:
                # A follow-up may not fetch weather again, so keep what we already have.
                earlier = history[latest_plan]["weather"] if latest_plan is not None else []
                reply["weather"] = result["weather"] + earlier
                reply["content"] = as_text(result["plan"])
                reply["photos"] = photos_for(result["plan"])
                previous = history[latest_plan] if latest_plan is not None else None
                if previous and previous["plan"]["city"] == result["plan"]["city"]:
                    reply["stays"], reply["stay"] = previous["stays"], previous.get("stay")
                else:
                    reply["stays"] = find_stays(result["plan"]["city"])
    except groq.RateLimitError as error:
        reply = {"role": "assistant", "content": "The free limit is used up for now. Wait a minute and try again." + error_note(error)}
    except groq.AuthenticationError as error:
        reply = {"role": "assistant", "content": "The Groq key was rejected. Check GROQ_API_KEY in the app's secrets." + error_note(error)}
    except groq.APIError as error:
        logging.exception("Groq request failed")
        reply = {"role": "assistant", "content": "Something went wrong reaching the model. Please try again." + error_note(error)}
    history.append(reply)
    st.rerun()
