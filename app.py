"""Streamlit interface. Run with: streamlit run app.py"""
import json
from datetime import date, timedelta

import streamlit as st

from travel_agent.agent import run_agent
from travel_agent.config import CITY_COORDINATES, has_api_key
from travel_agent.formatter import to_markdown
from travel_agent.planner import TripRequest, plan_trip

st.set_page_config(page_title="AI Travel Planner", page_icon="✈️")
st.title("✈️ Agentic AI Travel Planner")
cities = list(CITY_COORDINATES)

with st.sidebar.form("trip"):
    origin = st.selectbox("From", cities, index=cities.index("Delhi"))
    destination = st.selectbox("To", cities, index=cities.index("Kolkata"))
    start = st.date_input("Start date", date.today() + timedelta(days=3))
    days = st.slider("Days", 3, 7, 3)
    travellers = st.number_input("Travellers", 1, 8, 1)
    budget = st.number_input("Budget in ₹ (0 = no limit)", 0, step=1000)
    flight_priority = st.radio("Flight", ["cheapest", "fastest"], horizontal=True)
    hotel_priority = st.selectbox("Hotel", ["value", "cheapest", "highest_rated"])
    min_stars = st.slider("Minimum stars", 1, 5, 1)
    amenities = st.multiselect("Amenities", ["wifi", "pool", "gym", "spa",
                                             "breakfast", "parking"])
    interests = st.multiselect("Interests", ["beach", "fort", "lake", "market",
                                             "monument", "museum", "park", "temple"])
    max_stops = st.slider("Maximum flight stops", 0, 3, 1)
    notes = st.text_area("Anything else? (AI mode only)")
    use_ai = st.toggle("Use AI agent", value=has_api_key(), disabled=not has_api_key())
    submitted = st.form_submit_button("Plan my trip")

if not has_api_key():
    st.info("No API key found, so the rule-based planner is used. See README.md.")

if submitted:
    try:
        request = TripRequest(origin, destination, start, days, int(travellers),
                              int(budget) or None, hotel_priority, flight_priority,
                              min_stars, amenities, interests, max_stops)
        with st.spinner("Planning..."):
            if use_ai:
                try:
                    plan = run_agent(request, notes)
                except Exception as error:  # provider errors vary by SDK
                    st.warning(f"AI agent failed ({error}). Showing rule-based plan.")
                    plan = plan_trip(request)
            else:
                plan = plan_trip(request)
        st.session_state["plan"] = plan
    except (ValueError, RuntimeError, IndexError) as error:
        st.session_state.pop("plan", None)
        st.error(str(error))

if plan := st.session_state.get("plan"):
    readable, raw = st.tabs(["Itinerary", "JSON"])
    readable.markdown(to_markdown(plan))
    raw.json(plan)
    st.download_button("Download JSON", json.dumps(plan, indent=2), "itinerary.json")
