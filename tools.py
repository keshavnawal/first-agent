"""The agent's tools: plain Python functions the model can ask us to run."""
from datetime import date

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(city: str) -> dict:
    """Return the daily forecast (up to 16 days) for a city."""
    try:
        found = requests.get(GEOCODE_URL, params={"name": city, "count": 1}, timeout=10)
        found.raise_for_status()
        places = found.json().get("results")
        if not places:
            return {"error": f"No place called '{city}' was found. Ask the user to check the spelling."}
        place = places[0]

        forecast = requests.get(
            FORECAST_URL,
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": 16,
                "timezone": "auto",
            },
            timeout=10,
        )
        forecast.raise_for_status()
        daily = forecast.json()["daily"]
    except (requests.RequestException, KeyError, ValueError):
        return {"error": "The weather service is unavailable. Plan without a forecast and say so."}

    # One short line per day keeps token use low on the free plan.
    days = [
        f"{date.fromisoformat(day):%a %d %b %Y}: {low} to {high} C, rain chance {rain}%"
        for day, high, low, rain in zip(
            daily["time"],
            daily["temperature_2m_max"],
            daily["temperature_2m_min"],
            daily["precipitation_probability_max"],
        )
    ]
    return {"place": place["name"], "country": place.get("country", ""), "forecast": days}


FUNCTIONS = {"get_weather": get_weather}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Daily weather forecast for a city, covering the next 16 days.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "description": "City name only, e.g. 'Jaipur'"}},
                "required": ["city"],
            },
        },
    }
]
