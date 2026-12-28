"""The shape of a trip plan, and helpers that work on it."""
import re
from datetime import date, timedelta
from urllib.parse import quote_plus

SLOTS = ("morning", "afternoon", "evening")
MAX_DAYS = 10

_STOP = {
    "type": "object",
    "properties": {
        "place": {"type": "string", "description": "Name of one real place, nothing else"},
        "note": {"type": "string", "description": "What to do there, at most 15 words"},
        "alt": {"type": "string", "description": "A different real place the user could swap in"},
    },
    "required": ["place", "note", "alt"],
}

PLAN_TOOL = {
    "type": "function",
    "function": {
        "name": "present_plan",
        "description": "Show a new or changed trip plan to the user as visual cards.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "summary": {"type": "string", "description": "One friendly sentence about the trip"},
                "days": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "date": {"type": "string", "description": "YYYY-MM-DD"},
                            "title": {"type": "string", "description": "Theme of the day, a few words"},
                            "morning": _STOP,
                            "afternoon": _STOP,
                            "evening": _STOP,
                            "food": {"type": "string", "description": "One local dish to try"},
                        },
                        "required": ["date", "title", *SLOTS, "food"],
                    },
                },
            },
            "required": ["city", "summary", "days"],
        },
    },
}


def clean_plan(raw: dict) -> dict | None:
    """Keep only well-formed days, because a model can send the wrong shape."""
    try:
        days = [
            {
                "date": str(day["date"]),
                "title": str(day.get("title", "")),
                "food": str(day.get("food", "")),
                **{s: {key: str(day[s].get(key, "")) if key != "place" else str(day[s]["place"]) for key in ("place", "note", "alt")}
                   for s in SLOTS},
            }
            for day in raw["days"][:MAX_DAYS]
        ]
        if not days:
            return None
        return {"city": str(raw["city"]), "summary": str(raw.get("summary", "")), "days": days}
    except (KeyError, TypeError, AttributeError):
        return None


def map_link(place: str, city: str) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{place}, {city}")


def label(day_iso: str) -> str:
    try:
        return f"{date.fromisoformat(day_iso):%a %d %b %Y}"
    except ValueError:
        return day_iso


def weather_for(day_iso: str, results: list) -> str:
    """Weather comes from the tool's data, never from the model's text."""
    prefix = label(day_iso) + ":"
    for result in results:
        for line in result.get("forecast", []):
            if line.startswith(prefix):
                return line[len(prefix):].strip()
    return ""


def escape(text: str) -> str:
    """Names come from the model or public map data, so show them as plain text."""
    return re.sub(r"([\\`*_\[\]()<>#|!$~])", r"\\\1", text)


def end_date(day_iso: str) -> str:
    """Check-out is the morning after the last day."""
    try:
        return (date.fromisoformat(day_iso) + timedelta(days=1)).isoformat()
    except ValueError:
        return ""


def as_text(plan: dict) -> str:
    """Short version kept in chat history, to save free-plan tokens."""
    lines = [f"Plan for {plan['city']}:"]
    for day in plan["days"]:
        stops = ", ".join(day[s]["place"] for s in SLOTS)
        lines.append(f"{day['date']}: {stops}; try {day['food']}")
    return "\n".join(lines)
