"""Command line interface. Example:
python cli.py Delhi Kolkata --start 2026-12-28 --days 3
"""
import argparse
import json
from datetime import date, timedelta

from travel_agent.agent import run_agent
from travel_agent.config import has_api_key
from travel_agent.formatter import to_markdown
from travel_agent.planner import TripRequest, plan_trip


def main() -> None:
    parser = argparse.ArgumentParser(description="Agentic travel planner")
    parser.add_argument("origin")
    parser.add_argument("destination")
    parser.add_argument("--start", type=date.fromisoformat,
                        default=date.today() + timedelta(days=3))
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--travellers", type=int, default=1)
    parser.add_argument("--budget", type=int)
    parser.add_argument("--max-stops", type=int, default=1)
    parser.add_argument("--notes", default="")
    parser.add_argument("--offline", action="store_true", help="skip the LLM")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args()
    try:
        request = TripRequest(args.origin, args.destination, args.start, args.days,
                              args.travellers, args.budget, max_stops=args.max_stops)
        if args.offline or not has_api_key():
            print("[rule-based planner]")
            plan = plan_trip(request)
        else:
            plan = run_agent(request, args.notes)
    except Exception as error:  # show a clean message instead of a traceback
        raise SystemExit(f"Error: {error}")
    print(json.dumps(plan, indent=2) if args.json else to_markdown(plan))


if __name__ == "__main__":
    main()
