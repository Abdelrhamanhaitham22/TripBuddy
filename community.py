from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from auth import database
from database import community as posts
from database.limits import reserve_attempt
from services.explore import directory

community = Blueprint("community", __name__)
KINDS = {"experience": "Experience", "tip": "Travel tip", "recommendation": "Recommendation"}


def place_options():
    guide = directory()
    places = guide["attractions"] + guide["listings"]
    return {str(p["id"]): p for p in sorted(places, key=lambda p: p["name"].casefold())}


def post_number(raw):
    # SQLite IDs are positive signed 64-bit integers.
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 19 or not 0 < int(raw) < 2**63:
        abort(400)
    return int(raw)


def board(places, error=None):
    kind = request.args.get("kind", "")
    place = request.args.get("place", "")
    if (kind and kind not in KINDS) or (place and place not in places):
        abort(400)
    before = post_number(request.args["before"]) if "before" in request.args else None
    entries, cursor = posts.feed(database(), kind, place, before)
    return render_template("community.html", kinds=KINDS, places=places, entries=entries,
                           kind=kind, place=place, cursor=cursor, error=error)


@community.get("/community")
def page():
    return board(place_options())


@community.post("/community")
@login_required
def publish():
    places = place_options()
    kind = request.form.get("kind")
    place = request.form.get("place") or None
    body = request.form.get("body", "").strip()
    if kind not in KINDS or (place and place not in places):
        return board(places, "Choose a valid topic and place."), 400
    if kind == "recommendation" and not place:
        return board(places, "Choose a place or service to recommend."), 400
    if not 1 <= len(body) <= 1200 or "\x00" in body:
        return board(places, "Write between 1 and 1,200 characters."), 400
    author = current_user.user_id
    buckets = [(f"posts:user:{author}", 6), (f"posts:address:{request.remote_addr}", 30)]
    if not reserve_attempt(database(), buckets):
        return board(places, "Posting limit reached. Try again in 15 minutes."), 429
    posts.publish(database(), author, dict(kind=kind, place=place, body=body))
    return redirect(url_for("community.page"), 303)


@community.post("/community/<number>/remove")
@login_required
def remove(number):
    try:
        posts.remove(database(), current_user.user_id, post_number(number))
    except LookupError:
        abort(404)
    return redirect(url_for("community.page"), 303)
