from services.planner import distance_km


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
