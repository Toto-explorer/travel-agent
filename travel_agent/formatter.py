"""Turn an itinerary dictionary into readable Markdown."""


def _flight(label: str, flight: dict | None) -> str:
    if not flight:
        return f"- **{label}:** not available in the dataset"
    hours, minutes = divmod(flight["duration_minutes"], 60)
    return (f"- **{label}:** {' → '.join(flight['route'])} | "
            f"{', '.join(flight['airlines'])} | departs {flight['departs_at']} | "
            f"{hours}h {minutes}m | ₹{flight['price']:,} per person")


def to_markdown(plan: dict) -> str:
    trip, hotel, budget = plan["trip"], plan["hotel"], plan["budget"]
    lines = [f"## {trip['days']}-day trip: {trip['origin']} to {trip['destination']}",
             f"Starts {trip['start_date']} · {trip['travellers']} traveller(s)"]
    lines += [f"> ⚠️ {w}" for w in plan["warnings"]]
    lines += ["", "### Flights", _flight("Outbound", plan["flights"]["outbound"]),
              _flight("Return", plan["flights"]["return"]), "", "### Hotel",
              f"**{hotel['name']}** · {hotel['stars']}★ · "
              f"₹{hotel['price_per_night']:,}/night · {', '.join(hotel['amenities'])}",
              "", "### Day-wise plan"]
    for day in plan["days"]:
        w = day["weather"]
        temp = f", {w['min_temp']}–{w['max_temp']}°C" if w["max_temp"] is not None else ""
        places = "; ".join(f"{p['name']} ({p['type']}, {p['rating']})"
                           for p in day["places"]) or "Free day / local exploring"
        lines += [f"**Day {day['day']} ({day['date']})**", f"- Visit: {places}",
                  f"- Weather: {w['condition']}{temp} · {w['source']}"]
    lines += ["", "### Budget", f"- Flights: ₹{budget['flights']:,}",
              f"- Hotel: ₹{budget['hotel']:,}",
              f"- Food and local travel: ₹{budget['food_and_local_travel']:,}",
              f"- **Total: ₹{budget['total']:,}**", "",
              "### Why these choices", plan["reasoning"] or "Not provided."]
    return "\n".join(lines)
