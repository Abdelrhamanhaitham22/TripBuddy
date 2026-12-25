def expenses(preferences, itinerary):
    admission = sum(stop["entry_fee"] for stop in itinerary)
    extras = preferences["extra_expenses"]
    total = admission + extras
    return {
        "currency": "EGP",
        "entry_fees": admission,
        "extra_expenses": extras,
        "total": total,
        "remaining": preferences["budget"] - total,
    }
