from math import asin, ceil, cos, radians, sin, sqrt

from services.budget import expenses, remaining_for_visits

EARTH_RADIUS_KM = 6371
# Planning assumptions (km/h, overhead minutes), independent of live routes or fares.
TRAVEL = {"Walking": (4, 2), "Public transit": (18, 15), "Taxi": (20, 5), "Car": (20, 12)}
DEFAULT_MODE = "No preference"
MODES = (DEFAULT_MODE, *TRAVEL)


def transport_mode(fields):
    mode = fields.get("transport", DEFAULT_MODE)
    if mode not in MODES:
        raise ValueError("Choose a listed transport option.")
    return mode


def distance_km(origin, destination):
    start = radians(origin["latitude"])
    end = radians(destination["latitude"])
    longitude = radians(destination["longitude"] - origin["longitude"])
    chord = sin((end - start) / 2) ** 2 + cos(start) * cos(end) * sin(longitude / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1, chord)))


def transfer(distance, mode):
    options = {
        name: overhead + ceil(distance * 60 / speed)
        for name, (speed, overhead) in TRAVEL.items()
    }
    minutes = 10 + ceil(distance * 60 / 15) if mode == DEFAULT_MODE else options[mode]
    return {
        "travel_minutes": minutes,
        "transfer": {
            "km": round(distance, 2),
            "options": options,
            "suggestion": "Walking" if distance <= 1.5 else "Public transit",
        },
    }


def next_stop(candidates, previous, limits, mode):
    minutes, funds = limits
    options = []
    for place in candidates:
        if place["entry_fee"] > funds:
            continue
        distance = distance_km(previous, place)
        leg = transfer(distance, mode)
        if leg["travel_minutes"] + place["duration_minutes"] <= minutes:
            options.append((distance, place | leg))
    # The guide order breaks distance ties.
    if not options:
        return None
    return min(options, key=lambda option: option[0])[1]


def starting_options(guide, preferences, funds):
    candidates = [
        place for place in guide
        if place["category"] in preferences["interests"]
        and place["entry_fee"] <= funds
        and place["duration_minutes"] <= preferences["available_minutes"]
    ]
    if preferences["include_hidden_gems"]:
        candidates.sort(key=lambda place: not place["is_hidden_gem"])
    if origin := preferences.get("origin"):
        candidates.sort(key=lambda place: distance_km(origin, place))
    return candidates


def daily_starts(candidates, preferences, funds):
    if not candidates:
        return []
    first = candidates[preferences["variation"] % len(candidates)]
    starts = [first]
    funds -= first["entry_fee"]
    for place in candidates:
        if len(starts) == preferences["days"]:
            break
        if place != first and place["entry_fee"] <= funds:
            starts.append(place)
            funds -= place["entry_fee"]
    return starts


def itinerary_for(candidates, preferences, funds):
    # Reserve a starting visit per day before filling gaps with nearby stops.
    starts = daily_starts(candidates, preferences, funds)
    remaining = [place for place in candidates if place not in starts]
    funds -= sum(place["entry_fee"] for place in starts)
    fare = preferences["rates"]["per_transfer"]
    itinerary = []
    for day, first in enumerate(starts, 1):
        minutes = preferences["available_minutes"] - first["duration_minutes"]
        itinerary.append(first | {"day": day, "travel_minutes": 0})
        while stop := next_stop(remaining, itinerary[-1], (minutes, funds - fare), preferences["transport"]):
            itinerary.append(stop | {"day": day})
            remaining = [place for place in remaining if place["id"] != stop["id"]]
            funds -= stop["entry_fee"] + fare
            minutes -= stop["duration_minutes"] + stop["travel_minutes"]
    return itinerary


def trip_plan(guide, preferences):
    funds = remaining_for_visits(preferences)
    candidates = starting_options(guide, preferences, funds)
    itinerary = itinerary_for(candidates, preferences, funds)
    plan = summarize(itinerary, preferences) | {"starting_options": len(candidates)}
    if itinerary and (origin := preferences.get("origin")):
        plan["origin"] = {"name": origin["name"], "km": round(distance_km(origin, itinerary[0]), 2)}
    return plan


def summarize(itinerary, preferences):
    visits = sum(stop["duration_minutes"] for stop in itinerary)
    travel = sum(stop["travel_minutes"] for stop in itinerary)
    return {
        "itinerary": itinerary,
        "days": preferences["days"],
        "daily_minutes": preferences["available_minutes"],
        "transport": preferences["transport"],
        "rates": preferences["rates"],
        "expenses": expenses(preferences, itinerary),
        "visit_minutes": visits,
        "travel_minutes": travel,
        "total_minutes": visits + travel,
        "remaining_minutes": preferences["days"] * preferences["available_minutes"] - visits - travel,
        "message": "" if itinerary else "Try more time, a larger budget or different interests.",
    }
