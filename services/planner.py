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
        distance = distance_km(previous, place) if previous else 0
        travel = TRANSFER_MINUTES + ceil(distance * 60 / SPEED_KMH) if previous else 0
        if travel + place["duration_minutes"] <= minutes:
            options.append((distance, place | {"travel_minutes": travel}))
    # The guide order breaks distance ties and determines the first stop.
    if not options:
        return None
    return min(options, key=lambda option: option[0])[1]


def itinerary_for(guide, preferences):
    candidates = [place for place in guide if place["category"] in preferences["interests"]]
    if preferences["include_hidden_gems"]:
        candidates.sort(key=lambda place: not place["is_hidden_gem"])

    minutes = preferences["available_minutes"]
    funds = preferences["budget"] - preferences["extra_expenses"]
    itinerary = []
    previous = None
    while stop := next_stop(candidates, previous, minutes, funds):
        itinerary.append(stop)
        candidates = [place for place in candidates if place["id"] != stop["id"]]
        funds -= stop["entry_fee"]
        minutes -= stop["duration_minutes"] + stop["travel_minutes"]
        previous = stop
    return itinerary


def trip_plan(guide, preferences):
    itinerary = itinerary_for(guide, preferences)
    visits = sum(stop["duration_minutes"] for stop in itinerary)
    travel = sum(stop["travel_minutes"] for stop in itinerary)
    return {
        "itinerary": itinerary,
        "expenses": expenses(preferences, itinerary),
        "visit_minutes": visits,
        "travel_minutes": travel,
        "total_minutes": visits + travel,
        "remaining_minutes": preferences["available_minutes"] - visits - travel,
        "message": "" if itinerary else "Try more time, a larger budget or different interests.",
    }
