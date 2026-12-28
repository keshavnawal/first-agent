"""Free photos and coordinates from Wikipedia. No key needed."""
import re

import requests

API_URL = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "first-agent-travel-planner/2.0 (learning project)"}
# Words too common to prove that an article is about the same place.
GENERIC = {"the", "of", "and", "at", "in", "fort", "palace", "temple", "market", "bazaar", "lake",
           "museum", "garden", "road", "beach", "park", "cafe", "restaurant", "street", "old", "city"}


def _words(text: str) -> set:
    return set(re.findall(r"[a-z]+", text.lower()))


def matches(place: str, title: str, city: str) -> bool:
    """A wrong photo is worse than none, so require a distinctive word in common."""
    wanted = _words(place) - GENERIC - _words(city)
    if wanted:
        return bool(wanted & _words(title))
    return _words(place) <= _words(title)


def find_place(place: str, city: str = "") -> dict:
    """Return {"image", "page", "lat", "lon"} for a place, or {} if unsure."""
    try:
        response = requests.get(
            API_URL,
            params={
                "action": "query", "format": "json", "generator": "search",
                "gsrsearch": f"{place} {city}".strip(), "gsrlimit": 3,
                "prop": "pageimages|coordinates|info", "inprop": "url",
                "piprop": "thumbnail", "pithumbsize": 960, "pilimit": 3, "colimit": 3,
            },
            headers=HEADERS,
            timeout=8,
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {}).values()
    except (requests.RequestException, ValueError):
        return {}

    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        if not matches(place, page.get("title", ""), city):
            continue
        found = {"page": page.get("fullurl", "")}
        if page.get("thumbnail"):
            found["image"] = page["thumbnail"]["source"]
        if page.get("coordinates"):
            found["lat"] = page["coordinates"][0]["lat"]
            found["lon"] = page["coordinates"][0]["lon"]
        return found
    return {}
