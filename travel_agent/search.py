"""Flight, hotel and place search with filtering and ranking."""
from datetime import datetime

from .config import MIN_LAYOVER_MINUTES
from .database import query

FLIGHT_SQL = """SELECT f.flight_id, a.airline_name AS airline,
  o.city_name AS origin, d.city_name AS destination,
  f.departure_time, f.arrival_time, f.price
  FROM flights f JOIN airlines a USING (airline_id)
  JOIN cities o ON o.city_id = f.origin_city_id
  JOIN cities d ON d.city_id = f.destination_city_id"""


def _clock(timestamp: str) -> int:
    moment = datetime.fromisoformat(timestamp)
    return moment.hour * 60 + moment.minute


def _describe(legs: list[dict]) -> dict:
    """Combine legs into one option. Flights are treated as daily schedules."""
    total, previous_arrival = 0, None
    for leg in legs:
        departs = _clock(leg["departure_time"])
        duration = int((datetime.fromisoformat(leg["arrival_time"])
                        - datetime.fromisoformat(leg["departure_time"])).total_seconds() // 60)
        if previous_arrival is not None:
            wait = (departs - previous_arrival) % 1440
            total += wait if wait >= MIN_LAYOVER_MINUTES else wait + 1440
        total += duration
        previous_arrival = (departs + duration) % 1440
    return {
        "flight_ids": [leg["flight_id"] for leg in legs],
        "airlines": [leg["airline"] for leg in legs],
        "route": [legs[0]["origin"]] + [leg["destination"] for leg in legs],
        "departs_at": legs[0]["departure_time"][11:16],
        "stops": len(legs) - 1,
        "duration_minutes": total,
        "price": sum(leg["price"] for leg in legs),
    }


def search_flights(origin: str, destination: str, sort_by: str = "cheapest",
                   max_stops: int = 1) -> list[dict]:
    """Return up to 5 routes, ranked by price ('cheapest') or time ('fastest')."""
    flights = query(FLIGHT_SQL)
    options = []

    def extend(city: str, legs: list, visited: set) -> None:
        for flight in flights:
            if flight["origin"] != city or flight["destination"] in visited:
                continue
            path = legs + [flight]
            if flight["destination"].lower() == destination.lower():
                options.append(_describe(path))
            elif len(path) <= max_stops:
                extend(flight["destination"], path, visited | {flight["destination"]})

    origin = origin.strip().title()
    extend(origin, [], {origin})
    key = "duration_minutes" if sort_by == "fastest" else "price"
    return sorted(options, key=lambda o: (o[key], o["price"]))[:5]


def search_hotels(city: str, min_stars: int = 1, max_price: int = 100000,
                  amenities: list[str] | None = None,
                  sort_by: str = "value") -> list[dict]:
    """Return hotels ranked by 'cheapest', 'highest_rated' or 'value'."""
    hotels = query(
        """SELECT h.hotel_id, h.hotel_name AS name, c.city_name AS city, h.stars,
           h.price_per_night, GROUP_CONCAT(a.amenity_name) AS amenities
           FROM hotels h JOIN cities c USING (city_id)
           LEFT JOIN hotel_amenities USING (hotel_id)
           LEFT JOIN amenities a USING (amenity_id)
           WHERE c.city_name = ? COLLATE NOCASE AND h.stars >= ?
             AND h.price_per_night <= ?
           GROUP BY h.hotel_id""", (city.strip(), min_stars, max_price))
    wanted = {item.lower() for item in amenities or []}
    for hotel in hotels:
        hotel["amenities"] = sorted((hotel["amenities"] or "").split(","))
    hotels = [h for h in hotels if wanted <= set(h["amenities"])]
    keys = {
        "cheapest": lambda h: (h["price_per_night"], -h["stars"]),
        "highest_rated": lambda h: (-h["stars"], h["price_per_night"]),
        "value": lambda h: h["price_per_night"] / h["stars"],
    }
    return sorted(hotels, key=keys.get(sort_by, keys["value"]))


def search_places(city: str, types: list[str] | None = None,
                  min_rating: float = 0) -> list[dict]:
    """Return attractions by rating, with preferred types listed first."""
    places = query(
        """SELECT p.place_id, p.place_name AS name, p.place_type AS type, p.rating
           FROM places p JOIN cities c USING (city_id)
           WHERE c.city_name = ? COLLATE NOCASE AND p.rating >= ?""",
        (city.strip(), min_rating))
    wanted = {item.lower() for item in types or []}
    return sorted(places, key=lambda p: (p["type"] not in wanted, -p["rating"]))
