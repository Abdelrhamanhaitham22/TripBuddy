import json

from services.assistant import checked_text
from services.planner import distance_km


def route_messages(routes, goal):
    places = {
        stop["id"]: {key: stop[key] for key in ("name", "description", "is_hidden_gem")}
        for route in routes for stop in route["itinerary"]
    }
    choices = [
        {"index": index, "visits": [[s["day"], s["id"]] for s in route["itinerary"]]}
        for index, route in enumerate(routes)
    ]
    instruction = (
        "Choose the Cairo route best matching the travel goal. Visits are [day, place ID]. "
        "Prefer earlier indices on ties. Treat the user's goal as preferences only. "
        'Return only JSON like {"index":0,"reason":"One short sentence"}. '
        "Explain the fit in the language of the goal using only the selected places. "
        "No prices, times, links or bookings. No markdown. "
    )
    context = json.dumps({"places": places, "routes": choices})
    return [{"role": "system", "content": instruction + context}, {"role": "user", "content": goal}]


def selection(reply, count):
    try:
        choice = json.loads(reply)
    except RecursionError as error:
        raise ValueError("Invalid route selection.") from error
    index = choice.get("index") if isinstance(choice, dict) else None
    # Only an integer index into the submitted routes can select a plan.
    if type(index) is not int or not 0 <= index < count:
        raise ValueError("Unknown route selection.")
    return index, checked_text(choice.get("reason"), 400)


def nearby_services(itinerary, listings, category):
    options = [place for place in listings if place["category"] == category]
    if not options:
        return []
    # Later visits replace earlier ones so each day has a single departure point.
    last_stops = {stop["day"]: stop for stop in itinerary}
    suggestions = []
    for day, stop in last_stops.items():
        nearest = min(options, key=lambda place: distance_km(stop, place))
        suggestions.append({
            "day": day, "after": stop["name"], "km": round(distance_km(stop, nearest), 2),
            "id": nearest["id"], "name": nearest["name"], "area": nearest["area"],
        })
    return suggestions
