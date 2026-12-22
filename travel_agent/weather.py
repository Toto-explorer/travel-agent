"""Open-Meteo weather lookup (free, no API key)."""
from datetime import date, timedelta

import requests

from .config import CITY_COORDINATES

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
CODES = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
         45: "Fog", 48: "Fog", 51: "Light drizzle", 53: "Drizzle",
         55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
         80: "Showers", 81: "Showers", 82: "Violent showers",
         95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"}


def get_weather(city: str, start: date, days: int) -> list[dict]:
    """Return one entry per trip day.

    Dates within the 16-day forecast window get a forecast. Other dates get
    last year's observed weather, clearly labelled as such.
    """
    latitude, longitude = CITY_COORDINATES[city.strip().title()]
    results = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        ahead = (day - date.today()).days
        if 0 <= ahead <= 15:
            url, target, source = FORECAST_URL, day, "forecast"
        else:
            target = day
            while target >= date.today() - timedelta(days=7):
                target -= timedelta(days=365)
            url, source = ARCHIVE_URL, f"observed on {target} (not a forecast)"
        entry = {"date": day.isoformat(), "condition": "Unavailable",
                 "max_temp": None, "min_temp": None, "source": source}
        try:
            response = requests.get(url, params={
                "latitude": latitude, "longitude": longitude, "timezone": "auto",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min",
                "start_date": target.isoformat(), "end_date": target.isoformat(),
            }, timeout=10)
            response.raise_for_status()
            daily = response.json()["daily"]
            entry.update(
                condition=CODES.get(daily["weather_code"][0], "Mixed"),
                max_temp=daily["temperature_2m_max"][0],
                min_temp=daily["temperature_2m_min"][0])
        except (requests.RequestException, KeyError, IndexError, ValueError):
            entry["source"] = "weather service unavailable"
        results.append(entry)
    return results
