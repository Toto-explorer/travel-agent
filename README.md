# Agentic AI-Based Travel Planning Assistant (LangChain)

## Problem and use case
Travellers compare flights, hotels, attractions and weather across many sites.
This assistant does it in one step and returns a justified itinerary. Travel
agencies and booking platforms can use it for self-service planning.

## Setup (Python 3.10+)
Windows (PowerShell):

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env

macOS / Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env

Put a free Groq key (https://console.groq.com/keys) in `.env` as `GROQ_API_KEY`.
Without a key, a rule-based planner runs instead. It is **not** the agent, so
add a key before your demo.

## Run

    streamlit run app.py
    python cli.py Delhi Kolkata --start 2027-01-05 --days 3
    python cli.py Delhi Kolkata --offline --json
    python -m pytest

## Architecture
    UI/CLI -> LangChain agent (create_agent, tool-calling ReAct loop)
           -> tools: flights, hotels, places, weather, budget, finalize
           -> SQLite (built from data/*.json) + Open-Meteo
           -> validated itinerary (JSON + Markdown)

| File | Purpose |
|---|---|
| travel_agent/database.py | Normalised, indexed SQLite schema |
| travel_agent/search.py | Filtering and ranking, connecting flights |
| travel_agent/weather.py | Forecast or last year's observed weather |
| travel_agent/planner.py | Validation, budget, rule-based planner |
| travel_agent/agent.py | Tools and agent |
| travel_agent/formatter.py | Readable output |

The LLM chooses the options. Python validates the ids and calculates every price,
so the model cannot invent flights or totals. The `reasoning` text is written
by the model.

## Assumptions and data limitations
- Dataset flight dates are in 2025, so flights are treated as daily schedules.
- There is no direct Delhi to Goa flight. Routes exist only with several stops.
- Hotels have no user rating, so "highest rated" means most stars.
- Some place names conflict with their type ("Famous Fort" is typed `lake`).
  The `type` field is used.
- Only 5 places per city, so longer trips include free days.
- Forecasts cover 16 days. Other dates show last year's weather, labelled.
- Two travellers share a room. Daily expense is INR 1,250 per person.
- After editing the JSON files, delete `travel.db` to rebuild it.

## Push to GitHub
    git init
    git add .
    git commit -m "Agentic travel planning assistant"
    git branch -M main
    git remote add origin https://github.com/<your-username>/<repo>.git
    git push -u origin main
