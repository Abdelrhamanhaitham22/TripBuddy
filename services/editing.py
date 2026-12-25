from services.budget import RATES
from services.planner import distance_km, summarize, transfer, transport_mode


def number(form, key, minimum, maximum):
    raw = form.get(key, "")
    if not raw.isdecimal() or len(raw) > 19 or not minimum <= int(raw) <= maximum:
        raise ValueError(f"Choose {key.replace('_', ' ')} from {minimum} to {maximum}.")
    return int(raw)


def slots(trip, guide, form):
    stops = trip["itinerary"]
    if form:
        return list(zip(form.getlist("stop"), form.getlist("day")))[:max(len(stops), len(guide))]
    rows = [(str(stop["id"]), str(stop.get("day", 1))) for stop in stops]
    return rows + [("", "1")] * (len(guide) - len(rows))


def selected_days(form, guide, days):
    places = {str(place["id"]): place for place in guide}
    schedule = [[] for _ in range(days)]
    ids, dates = form.getlist("stop"), form.getlist("day")
    if len(ids) != len(dates):
        raise ValueError("Reload the editor to see the current guide.")
    valid_days = {str(index + 1) for index in range(days)}
    for key, day in zip(ids, dates):
        if not key:
            continue
        if key not in places:
            raise ValueError("Choose each available stop only once.")
        if day not in valid_days:
            raise ValueError("Keep every stop within the trip dates.")
        schedule[int(day) - 1].append(places.pop(key))
    if not any(schedule):
        raise ValueError("Choose at least one stop.")
    return schedule


def timed_visits(schedule, limits):
    itinerary = []
    for day, visits in enumerate(schedule, 1):
        remaining = limits["available_minutes"]
        for index, place in enumerate(visits):
            leg = transfer(distance_km(visits[index - 1], place), limits["transport"]) if index else {"travel_minutes": 0}
            remaining -= leg["travel_minutes"] + place["duration_minutes"]
            if remaining < 0:
                raise ValueError(f"Day {day} exceeds your time limit including transfers.")
            itinerary.append(place | leg | {"day": day})
    return itinerary


def rebuild(form, guide):
    limits = {
        "transport": transport_mode(form),
        "rates": {key: number(form, key, 0, 999999999) if key in form else 0 for key in RATES},
        "days": number(form, "days", 1, 7),
        "available_minutes": number(form, "daily_minutes", 1, 1440),
        "budget": number(form, "budget", 0, 999999999),
        "extra_expenses": number(form, "extras", 0, 999999999),
    }
    schedule = selected_days(form, guide, limits["days"])
    plan = summarize(timed_visits(schedule, limits), limits)
    if plan["expenses"]["remaining"] < 0:
        raise ValueError("Estimated expenses exceed the trip budget.")
    return plan
