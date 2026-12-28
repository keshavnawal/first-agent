"""Tests with a fake model and fake weather service: no key or network needed."""
import json
from types import SimpleNamespace as NS

import requests
from streamlit.testing.v1 import AppTest

import agent
import media
import plan
import stays
import tools


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []
        self.chat = NS(completions=self)

    def create(self, **kwargs):
        self.seen.append(list(kwargs["messages"]))
        return NS(choices=[NS(message=self.replies.pop(0))])


def tool_request(args='{"city": "Jaipur"}'):
    call = NS(id="call_1", function=NS(name="get_weather", arguments=args))
    return NS(content=None, tool_calls=[call])


def answer(text):
    return NS(content=text, tool_calls=None)


def test_agent_runs_tool_then_answers(monkeypatch):
    monkeypatch.setitem(agent.FUNCTIONS, "get_weather", lambda city: {"place": city})
    client = FakeClient([tool_request(), answer("Day 1: Amber Fort")])
    assert agent.run_agent(client, [{"role": "user", "content": "Jaipur"}]) ["text"] == "Day 1: Amber Fort"
    tool_message = client.seen[1][-1]
    assert tool_message["role"] == "tool"
    assert "Jaipur" in tool_message["content"]


def test_agent_stops_looping():
    client = FakeClient([tool_request("not json")] * agent.MAX_STEPS)
    assert "too many steps" in agent.run_agent(client, [{"role": "user", "content": "x"}])["text"]


def test_weather_failure_is_reported_not_raised(monkeypatch):
    def offline(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(tools.requests, "get", offline)
    assert "unavailable" in tools.get_weather("Jaipur")["error"]


def test_weather_formats_days(monkeypatch):
    payloads = [
        {"results": [{"name": "Jaipur", "country": "India", "latitude": 26.9, "longitude": 75.8}]},
        {"daily": {"time": ["2027-01-01"], "temperature_2m_max": [24], "temperature_2m_min": [9],
                   "precipitation_probability_max": [0]}},
    ]
    monkeypatch.setattr(
        tools.requests, "get",
        lambda *a, **k: NS(raise_for_status=lambda: None, json=lambda p=payloads.pop(0): p),
    )
    assert tools.get_weather("Jaipur")["forecast"] == ["Fri 01 Jan 2027: 9 to 24 C, rain chance 0%"]


def test_page_without_key_explains_what_to_do(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    page = AppTest.from_file("../app.py").run()
    assert not page.exception
    assert "GROQ_API_KEY" in page.info[0].value


def test_model_gets_weekdays_and_no_extra_fields():
    client = FakeClient([answer("ok")])
    agent.run_agent(client, [{"role": "user", "content": "x", "note": "n"}])
    system, user = client.seen[0]
    assert agent.calendar(agent.date(2026, 12, 28)).startswith("Tue 29 Dec 2026, Wed 30 Dec 2026")
    assert "Upcoming dates:" in system["content"]
    assert set(user) == {"role", "content"}


STOP = {"place": "Amber Fort", "note": "Explore", "alt": "Jaigarh Fort"}
DAY = {"date": "2027-01-01", "title": "Forts", "morning": STOP, "afternoon": STOP, "evening": STOP, "food": "Kachori"}


def plan_request(plan):
    call = NS(id="call_2", function=NS(name="present_plan", arguments=json.dumps(plan)))
    return NS(content=None, tool_calls=[call])


def test_agent_returns_structured_plan_after_bad_one():
    client = FakeClient([plan_request({"city": "Jaipur"}), plan_request({"city": "Jaipur", "days": [DAY]})])
    result = agent.run_agent(client, [{"role": "user", "content": "x"}])
    assert result["plan"]["days"][0]["morning"]["place"] == "Amber Fort"


def test_weather_comes_from_tool_data():
    results = [{"forecast": ["Fri 01 Jan 2027: 9 to 24 C, rain chance 0%"]}]
    assert plan.weather_for("2027-01-01", results) == "9 to 24 C, rain chance 0%"
    assert plan.weather_for("2027-02-01", results) == ""


def test_photo_match_rejects_other_places():
    assert media.matches("Amber Fort", "Amer Fort", "Jaipur") is False
    assert media.matches("Jal Mahal", "Jal Mahal", "Jaipur")
    assert not media.matches("City Palace", "Hawa Mahal", "Jaipur")


def test_page_shows_form_then_plan_cards(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr("media.find_place", lambda place, city="": {})
    monkeypatch.setattr("stays.find_stays", lambda city: {"Hostels": [{"name": "Zed Hostel", "stars": "", "website": ""}]})
    monkeypatch.setattr("groq.Groq", lambda api_key: FakeClient([plan_request({"city": "Jaipur", "days": [DAY]})]))
    monkeypatch.setitem(agent.FUNCTIONS, "get_weather", lambda city: {"forecast": []})
    page = AppTest.from_file("../app.py", default_timeout=20).run()
    page.text_input[0].input("Jaipur")
    page.button[0].click().run()
    assert not page.exception
    assert any("Amber Fort" in m.value for m in page.markdown)
    assert "Rainy day" in " ".join(b.label for b in page.button)
    page.toggle[0].set_value(True).run()
    glance = next(m.value for m in page.markdown if m.value.startswith("| Day"))
    assert "Jaigarh Fort" in glance
    next(b for b in page.button if b.label == "Pick").click().run()
    assert any("Stay:** Zed Hostel" in m.value for m in page.markdown)
    assert not page.exception


def test_photo_lookup_reads_image_and_location(monkeypatch):
    page = {"index": 1, "title": "Hawa Mahal", "fullurl": "u", "thumbnail": {"source": "i"},
            "coordinates": [{"lat": 26.9, "lon": 75.8}]}
    monkeypatch.setattr(media.requests, "get", lambda *a, **k: NS(
        raise_for_status=lambda: None, json=lambda: {"query": {"pages": {"1": page}}}))
    assert media.find_place("Hawa Mahal", "Jaipur") == {"page": "u", "image": "i", "lat": 26.9, "lon": 75.8}


def test_stays_are_grouped_and_unnamed_or_unsafe_ones_dropped():
    groups = stays.parse_stays([
        {"tags": {"tourism": "hostel", "name": "B", "website": "javascript:x"}},
        {"tags": {"tourism": "hotel", "name": "A", "stars": "4"}},
        {"tags": {"tourism": "hotel"}},
    ])
    assert list(groups) == ["Hotels", "Hostels"]
    assert groups["Hostels"][0]["website"] == ""


def test_names_cannot_inject_links():
    assert "](http" not in plan.escape("[x](http://bad)")


def test_links_and_error_code_show_when_the_model_fails(monkeypatch):
    import groq
    import httpx

    def limited(**kwargs):
        response = httpx.Response(429, request=httpx.Request("POST", "http://test"))
        raise groq.RateLimitError("x", response=response, body={"error": {"code": "rate_limit_exceeded"}})

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setitem(agent.FUNCTIONS, "get_weather", lambda city: {"forecast": []})
    monkeypatch.setattr("groq.Groq", lambda api_key: NS(chat=NS(completions=NS(create=limited))))
    page = AppTest.from_file("../app.py", default_timeout=20).run()
    page.text_input[0].input("Jaipur")
    page.button[0].click().run()
    assert not page.exception
    assert any("rate_limit_exceeded" in m.value for m in page.markdown)
    assert any("Quick links for Jaipur" in m.value for m in page.markdown)


def test_ten_day_trips_are_kept_and_get_more_room():
    assert len(plan.clean_plan({"city": "Jaipur", "days": [DAY] * 12})["days"]) == 10
    ask = lambda text: agent.output_budget([{"role": "user", "content": text}])
    assert ask("Plan a 10-day trip to Kerala") == 5000
    assert ask("Plan a 3-day trip to Goa") == 2500
