from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from api import preferences
from auth import database
from database import library
from database.guide import guide_entries
from services.planner import trip_plan

saved = Blueprint("saved", __name__)
PLACE = "<int(max=9223372036854775807):place>"
TRIP = "<int(max=9223372036854775807):trip_id>"


@saved.get("/saved")
@login_required
def collection():
    return render_template(
        "saved.html", title="Saved trips & places",
        trips=library.saved_trips(database(), current_user.user_id),
        places=library.favorites(database(), current_user.user_id),
    )


@saved.route(f"/api/favorites/{PLACE}", methods=["POST", "DELETE"])
@login_required
def favorite(place):
    if request.method == "DELETE":
        library.remove_favorite(database(), current_user.user_id, place)
    else:
        try:
            library.add_favorite(database(), current_user.user_id, place)
        except ValueError as error:
            return {"error": str(error)}, 404
    return "", 204


@saved.post(f"/saved/places/{PLACE}/remove")
@login_required
def forget_place(place):
    library.remove_favorite(database(), current_user.user_id, place)
    return redirect(url_for(".collection"), 303)


@saved.post(f"/saved/trips/{TRIP}/remove")
@login_required
def forget_trip(trip_id):
    library.delete_trip(database(), current_user.user_id, trip_id)
    return redirect(url_for(".collection"), 303)


def verified_snapshot(payload):
    guide = guide_entries()
    plan = trip_plan(guide, preferences(payload, guide))
    stops = plan["itinerary"]
    if not stops or payload.get("stop_ids") != [stop["id"] for stop in stops]:
        raise ValueError("The route has changed. Generate a new trip before saving.")
    keys = ("id", "name", "entry_fee", "duration_minutes", "travel_minutes", "opening_hours", "visit_notes")
    return {
        "itinerary": [{key: stop[key] for key in keys} for stop in stops],
        "expenses": plan["expenses"],
        "total_minutes": plan["total_minutes"],
    }


@saved.post("/api/trips")
@login_required
def save():
    try:
        snapshot = verified_snapshot(request.get_json(silent=True))
        library.save_trip(database(), current_user.user_id, snapshot)
    except ValueError as error:
        return {"error": str(error)}, 400
    return "", 204
