from flask import Blueprint, current_app, request, url_for

from database.guide import guide_entries, map_directory
from services.budget import RATES
from services.currency import RateCache, RatesUnavailable, convert
from services.explore import SECTIONS
from services.planner import transport_mode, trip_plan
from services.recommendations import nearby_services

api = Blueprint("api", __name__, url_prefix="/api")


@api.record_once
def configure_currency(state):
    state.app.extensions["tripbuddy_rates"] = RateCache()


@api.post("/convert")
def conversion():
    request.max_content_length = current_app.config["PLAN_REQUEST_BYTES"]
    try:
        return convert(request.get_json(silent=True), current_app.extensions["tripbuddy_rates"])
    except ValueError as error:
        return {"error": str(error)}, 400
    except RatesUnavailable:
        return {"error": "Currency estimates are temporarily unavailable. You can still plan in EGP."}, 503


def amount(raw, field):
    if type(raw) is not int or not 0 <= raw <= 999999999:
        raise ValueError(f"{field} must be a whole amount from 0 to 999999999 EGP.")
    return raw


def selected_categories(interests, guide):
    categories = {place["category"] for place in guide}
    if not isinstance(interests, list) or not interests:
        raise ValueError("Select at least one interest.")
    if any(not isinstance(name, str) or name not in categories for name in interests):
        raise ValueError("Choose interests from " + ", ".join(sorted(categories)) + ".")
    return set(interests)


def available_minutes(payload):
    hours = payload.get("available_hours")
    if type(hours) not in (int, float) or not 0 < hours <= 24:
        raise ValueError("Choose more than zero and at most 24 hours.")
    # Keep exact minute boundaries such as 2.05 hours despite binary rounding.
    return int(round(hours * 60, 10))


def route_options(payload):
    gems = payload.get("include_hidden_gems", False)
    if not isinstance(gems, bool):
        raise ValueError("include_hidden_gems must be true or false.")
    variation = payload.get("variation", 0)
    if type(variation) is not int or variation < 0:
        raise ValueError("Choose a nonnegative whole number for variation.")
    return {"variation": variation, "include_hidden_gems": gems}


def starting_landmark(payload, guide):
    if "origin" not in payload:
        return None
    key = payload["origin"]
    if type(key) is int:
        for place in guide:
            if place["id"] == key:
                return place
    raise ValueError("Select a starting landmark in the Cairo guide.")


def preferences(payload, guide):
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object with budget, available_hours and interests.")
    days = payload.get("days", 1)
    if type(days) is not int or not 1 <= days <= 7:
        raise ValueError("Choose 1 to 7 whole days.")
    budget = amount(payload.get("budget"), "budget")
    extras = amount(payload.get("extra_expenses", 0), "extra_expenses")
    if extras > budget:
        raise ValueError("Extra expenses cannot exceed the budget.")
    return {
        "origin": starting_landmark(payload, guide),
        "transport": transport_mode(payload),
        "rates": {key: amount(payload.get(key, 0), key) for key in RATES},
        "days": days,
        "budget": budget,
        "extra_expenses": extras,
        "available_minutes": available_minutes(payload),
        **route_options(payload),
        "interests": selected_categories(payload.get("interests"), guide),
    }


def service_category(payload):
    category = payload.get("service", "")
    if not isinstance(category, str) or (category and category not in SECTIONS):
        raise ValueError("Choose a listed service category.")
    return category


def with_services(plan, category):
    if not category or not plan["itinerary"]:
        return plan
    suggestions = nearby_services(plan["itinerary"], map_directory()["listings"], category)
    return plan | {"services": [
        suggestion | {"url": url_for("place", key=suggestion["id"])} for suggestion in suggestions
    ]}


@api.post("/plan")
def plan():
    request.max_content_length = current_app.config["PLAN_REQUEST_BYTES"]
    payload = request.get_json(silent=True)
    guide = guide_entries()
    try:
        route = trip_plan(guide, preferences(payload, guide))
        return with_services(route, service_category(payload))
    except ValueError as error:
        return {"error": str(error)}, 400
