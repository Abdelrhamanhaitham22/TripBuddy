import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, request

from services.planner import trip_plan

api = Blueprint("api", __name__, url_prefix="/api")


def guide_entries():
    with closing(sqlite3.connect(current_app.config["DATABASE"])) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT * FROM attractions ORDER BY id")
        return [dict(row, is_hidden_gem=bool(row["is_hidden_gem"])) for row in rows]


@api.get("/attractions")
def attractions():
    return guide_entries()


@api.get("/hidden-gems")
def hidden_gems():
    return [place for place in guide_entries() if place["is_hidden_gem"]]


def amount(raw, field):
    if type(raw) is not int or raw < 0:
        raise ValueError(f"{field} must be a nonnegative whole amount in EGP.")
    return raw


def selected_categories(interests, guide):
    categories = {place["category"] for place in guide}
    if not isinstance(interests, list) or not interests:
        raise ValueError("Select at least one interest.")
    if any(not isinstance(name, str) or name not in categories for name in interests):
        raise ValueError("Choose interests from " + ", ".join(sorted(categories)) + ".")
    return set(interests)


def preferences(payload, guide):
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object with budget, available_hours and interests.")
    budget = amount(payload.get("budget"), "budget")
    extras = amount(payload.get("extra_expenses", 0), "extra_expenses")
    if extras > budget:
        raise ValueError("Extra expenses cannot exceed the budget.")
    hours = payload.get("available_hours")
    if type(hours) not in (int, float) or not 0 < hours <= 24:
        raise ValueError("Choose more than zero and at most 24 hours.")
    gems = payload.get("include_hidden_gems", False)
    if not isinstance(gems, bool):
        raise ValueError("include_hidden_gems must be true or false.")
    variation = payload.get("variation", 0)
    if type(variation) is not int or variation < 0:
        raise ValueError("Choose a nonnegative whole number for variation.")
    return {
        "variation": variation,
        "budget": budget, "extra_expenses": extras,
        # Keep exact minute boundaries such as 2.05 hours despite binary rounding.
        "available_minutes": int(round(hours * 60, 10)),
        "interests": selected_categories(payload.get("interests"), guide),
        "include_hidden_gems": gems,
    }


@api.post("/plan")
def plan():
    request.max_content_length = 8192
    payload = request.get_json(silent=True)
    guide = guide_entries()
    try:
        trip = preferences(payload, guide)
    except ValueError as error:
        return {"error": str(error)}, 400
    return trip_plan(guide, trip)
