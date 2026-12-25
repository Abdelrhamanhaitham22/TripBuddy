from math import asin, ceil, cos, radians, sin, sqrt

from services.budget import expenses

EARTH_RADIUS_KM = 6371
SPEED_KMH = 15
TRANSFER_MINUTES = 10


def distance_km(origin, destination):
    start = radians(origin["latitude"])
    end = radians(destination["latitude"])
    longitude = radians(destination["longitude"] - origin["longitude"])
    chord = sin((end - start) / 2) ** 2 + cos(start) * cos(end) * sin(longitude / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1, chord)))


def next_stop(candidates, previous, minutes, funds):
    options = []
    for place in candidates:
        if place["entry_fee"] > funds:
            continue
        distance = distance_km(previous, place)
        travel = TRANSFER_MINUTES + ceil(distance * 60 / SPEED_KMH)
        if travel + place["duration_minutes"] <= minutes:
            options.append((distance, place | {"travel_minutes": travel}))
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
    return candidates


def itinerary_for(candidates, preferences, funds):
    if not candidates:
        return []
    first = candidates[preferences["variation"] % len(candidates)]
    minutes = preferences["available_minutes"]
    itinerary = []
    stop = first | {"travel_minutes": 0}
    while stop:
        itinerary.append(stop)
        candidates = [place for place in candidates if place["id"] != stop["id"]]
        funds -= stop["entry_fee"]
        minutes -= stop["duration_minutes"] + stop["travel_minutes"]
        stop = next_stop(candidates, stop, minutes, funds)
    return itinerary


def trip_plan(guide, preferences):
    funds = preferences["budget"] - preferences["extra_expenses"]
    candidates = starting_options(guide, preferences, funds)
    itinerary = itinerary_for(candidates, preferences, funds)
    visits = sum(stop["duration_minutes"] for stop in itinerary)
    travel = sum(stop["travel_minutes"] for stop in itinerary)
    return {
        "itinerary": itinerary,
        "starting_options": len(candidates),
        "expenses": expenses(preferences, itinerary),
        "visit_minutes": visits,
        "travel_minutes": travel,
        "total_minutes": visits + travel,
        "remaining_minutes": preferences["available_minutes"] - visits - travel,
        "message": "" if itinerary else "Try more time, a larger budget or different interests.",
    }
