"""Offline tests: weather and the LLM are faked."""
from datetime import date

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from travel_agent import planner, search
from travel_agent.agent import run_agent


@pytest.fixture(autouse=True)
def fake_weather(monkeypatch):
    monkeypatch.setattr(planner, "get_weather", lambda city, start, days: [
        {"date": "", "condition": "Clear", "max_temp": 30, "min_temp": 20,
         "source": "test"}] * days)


def make_request(**changes):
    values = dict(origin="Delhi", destination="Kolkata",
                  start_date=date(2027, 1, 5), days=3)
    return planner.TripRequest(**{**values, **changes})


def test_cheapest_flight():
    assert search.search_flights("Delhi", "Kolkata")[0]["price"] == 3779


def test_delhi_goa_needs_more_than_one_stop():
    assert search.search_flights("Delhi", "Goa", max_stops=1) == []


def test_budget():
    assert planner.estimate_budget(1000, 2000, 3, 2)["total"] == 13500


def test_missing_flight_is_reported():
    plan = planner.plan_trip(make_request(destination="Goa"))
    assert plan["flights"]["outbound"] is None
    assert plan["warnings"]


def test_invalid_city():
    with pytest.raises(ValueError):
        make_request(destination="Paris")


class FakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def test_agent_builds_itinerary():
    base = planner.plan_trip(make_request())
    call = {"name": "finalize_itinerary", "id": "1", "args": {
        "outbound_flight_ids": base["flights"]["outbound"]["flight_ids"],
        "return_flight_ids": [] if not base["flights"]["return"]
        else base["flights"]["return"]["flight_ids"],
        "hotel_id": base["hotel"]["hotel_id"],
        "place_ids": ["PLC0032", "PLC0033"], "reasoning": "test"}}
    model = FakeModel(responses=[AIMessage(content="", tool_calls=[call]),
                                 AIMessage(content="done")])
    plan = run_agent(make_request(), model=model)
    assert plan["tools_used"] == ["finalize_itinerary"]
