from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from auth import database
from database import community as posts
from database.limits import reserve_attempt
from services.explore import directory

community = Blueprint("community", __name__)
KINDS = {"experience": "Experience", "tip": "Travel tip", "recommendation": "Recommendation"}
TOPICS = {**KINDS, "review": "Review"}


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
    if (kind and kind not in TOPICS) or (place and place not in places):
        abort(400)
    before = post_number(request.args["before"]) if "before" in request.args else None
    entries, cursor = posts.feed(database(), kind, place, before)
    review = None
    if kind == "review" and place and current_user.is_authenticated:
        review = posts.own_review(database(), current_user.user_id, place)
    return render_template("community.html", kinds=KINDS, topics=TOPICS, places=places, entries=entries,
                           kind=kind, place=place, cursor=cursor, error=error, review=review)


@community.get("/community")
def page():
    return board(place_options())


def posting_error(body):
    if not 1 <= len(body) <= 1200 or "\x00" in body:
        return "Write between 1 and 1,200 characters.", 400
    author = current_user.user_id
    buckets = [(f"posts:user:{author}", 6), (f"posts:address:{request.remote_addr}", 30)]
    if not reserve_attempt(database(), buckets):
        return "Posting limit reached. Try again in 15 minutes.", 429
    return None


def draft(places):
    kind = request.form.get("kind")
    place = request.form.get("place") or None
    body = request.form.get("body", "").strip()
    if kind not in TOPICS or (place and place not in places):
        raise ValueError("Choose a valid topic and place.")
    if kind == "recommendation" and not place:
        raise ValueError("Choose a place or service to recommend.")
    if kind == "review":
        rating = request.form.get("rating")
        if not place or rating not in {"1", "2", "3", "4", "5"}:
            raise ValueError("Choose a place and a rating from 1 to 5.")
        return dict(kind=kind, place=place, body=body, rating=int(rating))
    return dict(kind=kind, place=place, body=body)


@community.post("/community")
@login_required
def publish():
    places = place_options()
    try:
        post = draft(places)
    except ValueError as error:
        return board(places, str(error)), 400
    failure = posting_error(post["body"])
    if failure:
        return board(places, failure[0]), failure[1]
    posts.publish(database(), current_user.user_id, post)
    if post["kind"] == "review":
        return redirect(url_for("community.page", kind="review", place=post["place"]), 303)
    return redirect(url_for("community.page"), 303)


@community.post("/community/<number>/remove")
@login_required
def remove(number):
    try:
        posts.remove(database(), current_user.user_id, post_number(number))
    except LookupError:
        abort(404)
    return redirect(url_for("community.page"), 303)
