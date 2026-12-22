"""Load the JSON datasets into a normalised, indexed SQLite database."""
import json
import sqlite3
from contextlib import closing

from .config import DATA_DIR, DB_PATH

SCHEMA = """
DROP TABLE IF EXISTS hotel_amenities; DROP TABLE IF EXISTS amenities;
DROP TABLE IF EXISTS flights; DROP TABLE IF EXISTS hotels;
DROP TABLE IF EXISTS places; DROP TABLE IF EXISTS airlines;
DROP TABLE IF EXISTS cities;
CREATE TABLE cities (city_id INTEGER PRIMARY KEY, city_name TEXT UNIQUE NOT NULL);
CREATE TABLE airlines (airline_id INTEGER PRIMARY KEY, airline_name TEXT UNIQUE NOT NULL);
CREATE TABLE flights (
    flight_id TEXT PRIMARY KEY,
    airline_id INTEGER NOT NULL REFERENCES airlines,
    origin_city_id INTEGER NOT NULL REFERENCES cities,
    destination_city_id INTEGER NOT NULL REFERENCES cities,
    departure_time TEXT NOT NULL, arrival_time TEXT NOT NULL,
    price INTEGER NOT NULL);
CREATE TABLE hotels (
    hotel_id TEXT PRIMARY KEY, hotel_name TEXT NOT NULL,
    city_id INTEGER NOT NULL REFERENCES cities,
    stars INTEGER NOT NULL, price_per_night INTEGER NOT NULL);
CREATE TABLE amenities (amenity_id INTEGER PRIMARY KEY, amenity_name TEXT UNIQUE NOT NULL);
CREATE TABLE hotel_amenities (
    hotel_id TEXT REFERENCES hotels, amenity_id INTEGER REFERENCES amenities,
    PRIMARY KEY (hotel_id, amenity_id));
CREATE TABLE places (
    place_id TEXT PRIMARY KEY, place_name TEXT NOT NULL,
    city_id INTEGER NOT NULL REFERENCES cities,
    place_type TEXT NOT NULL, rating REAL NOT NULL);
CREATE INDEX idx_flights_route ON flights (origin_city_id, destination_city_id);
CREATE INDEX idx_hotels_city ON hotels (city_id, price_per_night);
CREATE INDEX idx_places_city ON places (city_id, rating);
"""


def _load(name: str) -> list:
    with open(DATA_DIR / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)


def _lookup_id(con, table: str, prefix: str, value: str) -> int:
    """Insert a lookup value if new and return its id (names are internal)."""
    con.execute(f"INSERT OR IGNORE INTO {table} ({prefix}_name) VALUES (?)", (value,))
    return con.execute(
        f"SELECT {prefix}_id FROM {table} WHERE {prefix}_name = ?", (value,)
    ).fetchone()[0]


def build_database() -> None:
    """(Re)create the database from the JSON files."""
    with closing(sqlite3.connect(DB_PATH)) as con, con:
        con.executescript(SCHEMA)
        city = lambda name: _lookup_id(con, "cities", "city", name)
        for f in _load("flights"):
            con.execute("INSERT INTO flights VALUES (?,?,?,?,?,?,?)", (
                f["flight_id"], _lookup_id(con, "airlines", "airline", f["airline"]),
                city(f["from"]), city(f["to"]), f["departure_time"],
                f["arrival_time"], f["price"]))
        for h in _load("hotels"):
            con.execute("INSERT INTO hotels VALUES (?,?,?,?,?)", (
                h["hotel_id"], h["name"], city(h["city"]), h["stars"],
                h["price_per_night"]))
            for amenity in h["amenities"]:
                con.execute("INSERT INTO hotel_amenities VALUES (?,?)", (
                    h["hotel_id"], _lookup_id(con, "amenities", "amenity", amenity)))
        for p in _load("places"):
            con.execute("INSERT INTO places VALUES (?,?,?,?,?)", (
                p["place_id"], p["name"], city(p["city"]), p["type"], p["rating"]))


def query(sql: str, params: tuple = ()) -> list[dict]:
    """Run a parameterised SELECT and return rows as dictionaries."""
    if not DB_PATH.exists():
        build_database()
    try:
        with closing(sqlite3.connect(DB_PATH)) as con:
            con.row_factory = sqlite3.Row
            return [dict(row) for row in con.execute(sql, params)]
    except sqlite3.Error as error:
        raise RuntimeError(f"Database query failed: {error}") from error
