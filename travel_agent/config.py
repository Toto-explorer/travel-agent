"""Project-wide settings."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "travel.db"
MODEL = os.getenv("MODEL", "groq:openai/gpt-oss-120b")
DAILY_EXPENSE = 1250          # food + local travel, INR per person per day
MIN_LAYOVER_MINUTES = 60
MIN_DAYS, MAX_DAYS = 3, 7

CITY_COORDINATES = {
    "Delhi": (28.6139, 77.2090), "Mumbai": (19.0760, 72.8777),
    "Goa": (15.2993, 74.1240), "Bangalore": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707), "Hyderabad": (17.3850, 78.4867),
    "Kolkata": (22.5726, 88.3639), "Jaipur": (26.9124, 75.7873),
}


def has_api_key() -> bool:
    """Return True when the key for the selected model provider is set."""
    key = "GOOGLE_API_KEY" if MODEL.startswith("google") else "GROQ_API_KEY"
    return bool(os.getenv(key))
