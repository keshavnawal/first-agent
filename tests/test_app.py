"""Tests with a fake model and fake weather service: no key or network needed."""
from types import SimpleNamespace as NS

import requests
from streamlit.testing.v1 import AppTest

import agent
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
    assert agent.run_agent(client, [{"role": "user", "content": "Jaipur"}]) == "Day 1: Amber Fort"
    tool_message = client.seen[1][-1]
    assert tool_message["role"] == "tool"
    assert "Jaipur" in tool_message["content"]


def test_agent_stops_looping():
    client = FakeClient([tool_request("not json")] * agent.MAX_STEPS)
    assert "too many steps" in agent.run_agent(client, [{"role": "user", "content": "x"}])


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
