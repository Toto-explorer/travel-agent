"""LangChain tool-calling (ReAct-style) agent."""
import json

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.tools import tool

from . import search
from .config import MODEL
from .planner import TripRequest, assemble, estimate_budget
from .weather import get_weather

SYSTEM_PROMPT = """You are a travel planning agent. Use only tool results.
1. Search outbound and return flights, hotels and places.
2. Check the weather and estimate the budget. Compare options and respect the
   traveller's budget, priorities and interests. Put outdoor places on dry days.
3. Call finalize_itinerary exactly once with ids from the search results.
   Pass an empty list for a flight direction only if its search found nothing.
   Order place_ids by day: with N days, ids at positions 0, N go to day 1.
   In `reasoning`, explain briefly why you chose the flight, hotel and places.
If finalize_itinerary returns an error, fix the arguments and call it again."""


def build_tools(request: TripRequest, result: dict) -> list:
    """Create the agent's tools. The final plan is stored in `result`."""

    @tool
    def search_flights(origin: str, destination: str) -> str:
        """Find flight options between two cities, ranked by the traveller's priority."""
        return json.dumps(search.search_flights(
            origin, destination, request.flight_priority, request.max_stops))

        @tool
    def search_hotels(city: str, min_stars: int | None = None,
                      max_price: int | None = None,
                      sort_by: str | None = None) -> str:
        """Find hotels. sort_by is 'cheapest', 'highest_rated' or 'value'."""
        return json.dumps(search.search_hotels(
            city, min_stars or 1, max_price or 100000,
            sort_by=sort_by or "value")[:5])

    @tool
    def search_places(city: str) -> str:
        """Find attractions in a city with their type and rating."""
        return json.dumps(search.search_places(city, request.interests))

    @tool
    def weather_lookup(city: str) -> str:
        """Get the weather for each day of the trip in a city."""
        try:
            return json.dumps(get_weather(city, request.start_date, request.days))
        except KeyError:
            return f"Unknown city: {city}"

    @tool
    def budget_estimate(flight_price: int, price_per_night: int) -> str:
        """Estimate the trip total. flight_price is outbound + return per person."""
        return json.dumps(estimate_budget(
            flight_price, price_per_night, request.days, request.travellers))

    @tool
    def finalize_itinerary(outbound_flight_ids: list[str],
                           return_flight_ids: list[str], hotel_id: str,
                           place_ids: list[str], reasoning: str) -> str:
        """Submit your final choices to build the itinerary."""
        try:
            result["plan"] = assemble(request, outbound_flight_ids,
                                      return_flight_ids, hotel_id, place_ids, reasoning)
        except ValueError as error:
            return f"Error: {error}"
        return "Itinerary saved. Reply with one short sentence."

    return [search_flights, search_hotels, search_places, weather_lookup,
            budget_estimate, finalize_itinerary]


def run_agent(request: TripRequest, notes: str = "", model=None) -> dict:
    """Let the LLM plan the trip and return the structured itinerary."""
    result: dict = {}
    agent = create_agent(
        model=model or init_chat_model(MODEL, temperature=0),
        tools=build_tools(request, result), system_prompt=SYSTEM_PROMPT)
    prompt = (f"Plan this trip: {request}. Additional wishes: {notes or 'none'}.")
    state = agent.invoke({"messages": [{"role": "user", "content": prompt}]},
                         {"recursion_limit": 30})
    if "plan" not in result:
        raise RuntimeError("The agent did not produce a valid itinerary.")
    result["plan"]["tools_used"] = [
        call["name"] for message in state["messages"]
        for call in getattr(message, "tool_calls", [])]
    return result["plan"]
