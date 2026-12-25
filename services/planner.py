from math import asin, ceil, cos, radians, sin, sqrt

from services.budget import expenses, remaining_for_visits

EARTH_RADIUS_KM = 6371
SPEED_KMH = 15
TRANSFER_MINUTES = 10


def distance_km(origin, destination):
    start = radians(origin["latitude"])
    end = radians(destination["latitude"])
    longitude = radians(destination["longitude"] - origin["longitude"])
    chord = sin((end - start) / 2) ** 2 + cos(start) * cos(end) * sin(longitude / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1, chord)))


def transfer_minutes(distance):
    return TRANSFER_MINUTES + ceil(distance * 60 / SPEED_KMH)


def next_stop(candidates, previous, minutes, funds):
    options = []
    for place in candidates:
        if place["entry_fee"] > funds:
            continue
        distance = distance_km(previous, place)
        travel = transfer_minutes(distance)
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
        while stop := next_stop(remaining, itinerary[-1], minutes, funds - fare):
            itinerary.append(stop | {"day": day})
            remaining = [place for place in remaining if place["id"] != stop["id"]]
            funds -= stop["entry_fee"] + fare
            minutes -= stop["duration_minutes"] + stop["travel_minutes"]
    return itinerary


def trip_plan(guide, preferences):
    funds = remaining_for_visits(preferences)
    candidates = starting_options(guide, preferences, funds)
    itinerary = itinerary_for(candidates, preferences, funds)
    return summarize(itinerary, preferences) | {"starting_options": len(candidates)}


def summarize(itinerary, preferences):
    visits = sum(stop["duration_minutes"] for stop in itinerary)
    travel = sum(stop["travel_minutes"] for stop in itinerary)
    return {
        "itinerary": itinerary,
        "days": preferences["days"],
        "daily_minutes": preferences["available_minutes"],
        "rates": preferences["rates"],
        "expenses": expenses(preferences, itinerary),
        "visit_minutes": visits,
        "travel_minutes": travel,
        "total_minutes": visits + travel,
        "remaining_minutes": preferences["days"] * preferences["available_minutes"] - visits - travel,
        "message": "" if itinerary else "Try more time, a larger budget or different interests.",
    }
