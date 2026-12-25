import unicodedata

from flask import abort

from database.guide import cairo_directory

SECTIONS = {
    "sight": "More sights", "restaurant": "Restaurants", "cafe": "Cafés",
    "hotel": "Hotels", "mall": "Shopping centers", "hospital": "Hospitals",
    "pharmacy": "Pharmacies",
}
STOP_AREAS = {
    1: "Downtown", 2: "El Khalifa", 3: "Historic Cairo", 4: "Historic Cairo",
    5: "Old Cairo", 6: "Old Cairo", 7: "Historic Cairo", 8: "Roda Island",
    9: "Sayyida Zeinab", 10: "Historic Cairo", 11: "Roda Island",
    12: "Sayyida Zeinab", 13: "Old Cairo", 14: "Bab El Khalq", 15: "Downtown",
}


def directory():
    data = cairo_directory()
    for stop in data["attractions"]:
        stop["area"] = STOP_AREAS.get(stop["id"], "Cairo")
    return data


def find_place(data, key):
    for place in data["attractions"] + data["listings"]:
        if str(place["id"]) == key:
            return place
    abort(404)


def normalized(text):
    letters = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c))


def filter_options(args):
    filters = {key: args.get(key, "").strip() for key in ("q", "area", "category", "max_fee", "gems")}
    if any(len(value) > 100 for value in filters.values()):
        abort(400, "Keep each search field within 100 characters.")
    return {key: value for key, value in filters.items() if value}


def search(data, filters):
    places = data["attractions"] + data["listings"]
    areas = sorted({p["area"] for p in places})
    categories = sorted({p["category"] for p in places})
    terms = normalized(filters.get("q", "")).split()
    fee = filters.get("max_fee", "")
    if fee and (len(fee) > 9 or not fee.isdecimal()):
        abort(400, "Use a whole admission amount from 0 to 999999999 EGP.")

    limit = int(fee) if fee else None

    def matches(place):
        if any(key in filters and filters[key] != place[key] for key in ("category", "area")):
            return False
        if filters.get("gems") and not place["is_hidden_gem"]:
            return False
        if limit is not None and ("entry_fee" not in place or place["entry_fee"] > limit):
            return False
        if not terms:
            return True
        fields = [place.get(key, "") for key in ("name", "area", "category", "description", "tip")]
        text = normalized(" ".join(fields + [SECTIONS.get(place["category"], "")]))
        return all(term in text for term in terms)

    stops = [place for place in data["attractions"] if matches(place)]
    listings = [place for place in data["listings"] if matches(place)]
    visible = {p["category"] for p in listings}
    sections = {key: label for key, label in SECTIONS.items() if key in visible}
    return dict(data, attractions=stops, listings=listings, sections=sections,
                areas=areas, categories=categories, labels=SECTIONS, filters=filters)
