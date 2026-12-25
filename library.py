from flask import Blueprint, abort, make_response, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from api import preferences
from auth import database
from database import library, travelers
from profiles import currency_preferences
from database.guide import guide_entries
from services.budget import RATES
from services import editing, explore
from services.planner import MODES, trip_plan

saved = Blueprint("saved", __name__)
PLACE = "<int(max=9223372036854775807):place>"
TRIP = "<int(max=9223372036854775807):trip_id>"


@saved.get("/saved")
@login_required
def collection():
    ids = library.favorite_ids(database(), current_user.user_id)
    data = explore.directory()
    places = [p for p in data["attractions"] + data["listings"] if p["id"] in ids]
    return render_template(
        "saved.html", title="Saved trips & places",
        opened=request.args.get("open", type=int),
        **currency_preferences(travelers.profile(database(), current_user.user_id) or {}),
        trips=library.saved_trips(database(), current_user.user_id),
        places=sorted(places, key=lambda p: p["name"].casefold()),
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


@saved.post("/places/<path:key>")
@login_required
def update_place(key):
    filters = explore.filter_options(request.args)
    place = explore.find_place(explore.directory(), key)
    action = request.form.get("action")
    if action == "add":
        library.add_favorite(database(), current_user.user_id, place["id"])
    elif action == "remove":
        library.remove_favorite(database(), current_user.user_id, place["id"])
    else:
        abort(400)
    return redirect(url_for("place", key=key, **filters), 303)


@saved.post("/saved/places/<path:place>/remove")
@login_required
def forget_place(place):
    item = explore.find_place(explore.directory(), place)
    library.remove_favorite(database(), current_user.user_id, item["id"])
    return redirect(url_for(".collection"), 303)


@saved.route(f"/saved/trips/{TRIP}/edit", methods=["GET", "POST"])
@login_required
def edit_trip(trip_id):
    owner = current_user.user_id
    trip = library.owned_trip(database(), owner, trip_id)
    if not trip:
        abort(404)
    guide = guide_entries()
    error = None
    if request.method == "POST":
        try:
            plan = editing.rebuild(request.form, guide)
            revision = editing.number(request.form, "revision", 0, 2**63 - 1)
            library.update_trip(database(), owner, trip_id, (revision, trip_snapshot(plan)))
        except ValueError as problem:
            error = str(problem)
        else:
            return redirect(url_for(".collection", open=trip_id, _anchor=f"trip-{trip_id}"), 303)
    return render_template("edit_trip.html", title="Edit itinerary", error=error, guide=guide, rates=RATES, modes=MODES,
                           trip=trip, rows=editing.slots(trip, guide, request.form)), 400 if error else 200


@saved.post(f"/saved/trips/{TRIP}/sharing")
@login_required
def sharing(trip_id):
    action = request.form.get("action")
    if action not in {"share", "revoke"}:
        abort(400)
    try:
        revision = editing.number(request.form, "revision", 0, 2**63 - 1)
        library.change_sharing(database(), current_user.user_id, trip_id, (action, revision))
    except ValueError as error:
        abort(400, str(error))
    return redirect(url_for(".collection", open=trip_id, _anchor=f"trip-{trip_id}"), 303)


@saved.get("/shared/<token>")
def shared(token):
    trip = library.shared_trip(database(), token)
    if not trip:
        abort(404)
    response = make_response(render_template("shared.html", title="Cairo itinerary", trip=trip))
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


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
    return trip_snapshot(plan)


def trip_snapshot(plan):
    stops = plan["itinerary"]
    keys = ("day", "id", "name", "entry_fee", "duration_minutes", "travel_minutes", "opening_hours", "visit_notes")
    return {
        "itinerary": [{key: stop[key] for key in keys} for stop in stops],
        "transport": plan["transport"],
        "rates": plan["rates"],
        "days": plan["days"],
        "daily_minutes": plan["daily_minutes"],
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
