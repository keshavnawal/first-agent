"""Real places to stay, from OpenStreetMap. No key needed, and no prices."""
from urllib.parse import quote_plus, urlencode

import requests

from tools import GEOCODE_URL

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "first-agent-travel-planner/2.1 (learning project)"}
KINDS = {"hotel": "Hotels", "hostel": "Hostels", "guest_house": "Guest houses", "apartment": "Apartments",
         "motel": "Motels", "camp_site": "Camping"}
# Search words for every style of stay, so there is always somewhere to look.
STYLES = {"🎒 Hostels": "hostels", "💰 Budget hotels": "budget hotels", "🏡 Homestays": "homestays",
          "🛎️ Mid-range": "3 star hotels", "🏰 Heritage": "heritage hotels", "✨ Luxury": "5 star hotels and resorts"}


def parse_stays(elements: list, limit: int = 12) -> dict:
    """Group named places by kind, listing the best documented ones first."""
    groups = {}
    for element in elements:
        tags = element.get("tags", {})
        kind = KINDS.get(tags.get("tourism"))
        name = tags.get("name:en") or tags.get("name")
        if not kind or not name:
            continue
        website = tags.get("website") or tags.get("contact:website") or ""
        stay = {
            "name": name,
            "stars": tags.get("stars", ""),
            "website": website if website.startswith(("http://", "https://")) else "",
        }
        groups.setdefault(kind, {})[name] = stay
    return {
        kind: sorted(found.values(), key=lambda s: (not s["stars"], not s["website"], s["name"]))[:limit]
        for kind, found in sorted(groups.items(), key=lambda g: list(KINDS.values()).index(g[0]))
    }


def find_stays(city: str) -> dict:
    """Return {kind: [stay, ...]}, or {} when the free service can't answer."""
    try:
        found = requests.get(GEOCODE_URL, params={"name": city, "count": 1}, timeout=10)
        found.raise_for_status()
        place = found.json()["results"][0]
        query = (
            f'[out:json][timeout:10];nwr["tourism"~"^({"|".join(KINDS)})$"]["name"]'
            f'(around:8000,{place["latitude"]},{place["longitude"]});out tags 300;'
        )
        response = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=12)
        response.raise_for_status()
        return parse_stays(response.json()["elements"])
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return {}


def maps_search(words: str, city: str) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{words} in {city}")


def booking_search(city: str, checkin: str, checkout: str) -> str:
    return "https://www.booking.com/searchresults.html?" + urlencode(
        {"ss": city, "checkin": checkin, "checkout": checkout})
