RATES = {"food_daily": "Food per day", "lodging_nightly": "Lodging per night", "per_transfer": "Per transfer"}


def fixed_costs(preferences):
    days = preferences["days"]
    rates = preferences["rates"]
    return {
        "food": rates["food_daily"] * days,
        "lodging": rates["lodging_nightly"] * (days - 1),
    }


def remaining_for_visits(preferences):
    reserved = preferences["extra_expenses"] + sum(fixed_costs(preferences).values())
    if reserved > preferences["budget"]:
        raise ValueError("Food, lodging and extras exceed your trip budget.")
    return preferences["budget"] - reserved


def expenses(preferences, itinerary):
    admission = sum(stop["entry_fee"] for stop in itinerary)
    extras = preferences["extra_expenses"]
    allowances = fixed_costs(preferences)
    transfers = sum(stop["travel_minutes"] > 0 for stop in itinerary)
    allowances["transport"] = preferences["rates"]["per_transfer"] * transfers
    total = admission + extras + sum(allowances.values())
    return {
        **(allowances if any(preferences["rates"].values()) else {}),
        "currency": "EGP",
        "entry_fees": admission,
        "extra_expenses": extras,
        "total": total,
        "remaining": preferences["budget"] - total,
    }
