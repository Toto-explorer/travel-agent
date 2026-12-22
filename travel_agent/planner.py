"""Budget estimation, itinerary assembly and the rule-based planner."""
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from .config import CITY_COORDINATES, DAILY_EXPENSE, MAX_DAYS, MIN_DAYS
from .search import search_flights, search_hotels, search_places
from .weather import get_weather


@dataclass
class TripRequest:
    origin: str
    destination: str
    start_date: date
    days: int = 3
    travellers: int = 1
    budget: int | None = None
    hotel_priority: str = "value"
    flight_priority: str = "cheapest"
    min_stars: int = 1
    amenities: list = field(default_factory=list)
    interests: list = field(default_factory=list)
    max_stops: int = 1

    def __post_init__(self):
        self.origin = self.origin.strip().title()
        self.destination = self.destination.strip().title()
        if {self.origin, self.destination} - set(CITY_COORDINATES):
            raise ValueError(f"Cities must be among: {', '.join(CITY_COORDINATES)}")
        if self.origin == self.destination:
            raise ValueError("Origin and destination must differ.")
        if not MIN_DAYS <= self.days <= MAX_DAYS:
            raise ValueError(f"Days must be {MIN_DAYS}-{MAX_DAYS}.")
        if self.travellers < 1:
            raise ValueError("At least one traveller is required.")


def estimate_budget(flight_price: int, price_per_night: int, days: int,
                    travellers: int = 1) -> dict:
    """Flights + hotel (2 per room) + daily local expenses."""
    rooms = (travellers + 1) // 2
    budget = {
        "flights": flight_price * travellers,
        "hotel": price_per_night * (days - 1) * rooms,
        "food_and_local_travel": DAILY_EXPENSE * days * travellers,
    }
    budget["total"] = sum(budget.values())
    return budget


def _find(options: list, ids: list) -> dict | None:
    return next((o for o in options if o["flight_ids"] == ids), None)


def assemble(request: TripRequest, outbound_ids: list, return_ids: list,
             hotel_id: str, place_ids: list, reasoning: str = "") -> dict:
    """Validate the chosen ids against the data and build the itinerary."""
    warnings, flights = [], {}
    for label, ids, start, end in (
            ("outbound", outbound_ids, request.origin, request.destination),
            ("return", return_ids, request.destination, request.origin)):
        options = search_flights(start, end, request.flight_priority, request.max_stops)
        flights[label] = _find(options, ids) if ids else None
        if ids and not flights[label]:
            raise ValueError(f"{ids} is not a listed {start}->{end} option.")
        if not ids:
            if options:
                raise ValueError(f"A {start}->{end} flight exists; choose one.")
            warnings.append(f"No {label} flight {start} -> {end} with up to "
                            f"{request.max_stops} stop(s). Its cost is NOT in the total.")

    hotel = next((h for h in search_hotels(request.destination)
                  if h["hotel_id"] == hotel_id), None)
    if not hotel:
        raise ValueError(f"{hotel_id} is not a hotel in {request.destination}.")

    known = {p["place_id"]: p for p in search_places(request.destination)}
    chosen = [known[i] for i in dict.fromkeys(place_ids) if i in known]
    if not chosen:
        raise ValueError("Choose at least one place in the destination city.")

    weather = get_weather(request.destination, request.start_date, request.days)
    day_plans = [{
        "day": n + 1,
        "date": (request.start_date + timedelta(days=n)).isoformat(),
        "places": chosen[n::request.days][:2],
        "weather": weather[n],
    } for n in range(request.days)]

    flight_price = sum(f["price"] for f in flights.values() if f)
    budget = estimate_budget(flight_price, hotel["price_per_night"],
                             request.days, request.travellers)
    if request.budget and budget["total"] > request.budget:
        warnings.append(f"Over budget by INR {budget['total'] - request.budget:,}.")
    for label, flight in flights.items():
        if flight and flight["stops"] > 1:
            warnings.append(f"The {label} flight has {flight['stops']} stops.")
    if hotel["stars"] < request.min_stars:
        warnings.append("The hotel is below your minimum star rating.")
    missing = set(request.amenities) - set(hotel["amenities"])
    if missing:
        warnings.append(f"The hotel lacks: {', '.join(sorted(missing))}.")

    trip = asdict(request)
    trip["start_date"] = request.start_date.isoformat()
    return {"trip": trip, "flights": flights, "hotel": hotel, "days": day_plans,
            "budget": budget, "warnings": warnings, "reasoning": reasoning}


def plan_trip(request: TripRequest) -> dict:
    """Deterministic planner used when no LLM key is available."""
    def best(start, end):
        options = search_flights(start, end, request.flight_priority, request.max_stops)
        return options[0]["flight_ids"] if options else []

    hotels = (search_hotels(request.destination, request.min_stars,
                            amenities=request.amenities,
                            sort_by=request.hotel_priority)
              or search_hotels(request.destination, sort_by=request.hotel_priority))
    places = search_places(request.destination, request.interests)
    reasoning = (f"Flights ranked by {request.flight_priority}; hotel ranked by "
                 f"{request.hotel_priority}; places by your interests, then rating.")
    args = (request, best(request.origin, request.destination),
            best(request.destination, request.origin))
    plan = assemble(*args, hotels[0]["hotel_id"],
                    [p["place_id"] for p in places], reasoning)
    if request.budget and plan["budget"]["total"] > request.budget:
        cheapest = min(hotels, key=lambda h: h["price_per_night"])
        plan = assemble(*args, cheapest["hotel_id"], [p["place_id"] for p in places],
                        reasoning + " Switched to the cheapest hotel to save money.")
    return plan
