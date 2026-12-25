from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from auth import database
from database import library, travelers
from services.budget import RATES
from services.currency import CURRENCIES
from services.planner import DEFAULT_MODE, MODES

profiles = Blueprint("profiles", __name__)
CATEGORIES = {
    "History": "landmark", "Culture": "drama", "Shopping": "shopping-bag",
    "Nature": "trees", "Sightseeing": "camera", "Architecture": "building-2",
}
OPTIONS = {
    "avatar": ("🐫 Camel", "⛵ Sailboat", "🌴 Palm", "🦅 Eagle", "☀️ Sun"),
    "transport": MODES,
    "language": ("English", "Arabic"),
    "currency": CURRENCIES,
}


DEFAULTS = {"budget": 1500, "interests": ["history", "culture"]}


def currency_preferences(profile):
    return {"currencies": CURRENCIES, "currency": profile.get("currency", "EGP")}


def planner_defaults(example):
    defaults = dict(categories=CATEGORIES, rates=RATES, modes=MODES, transport=DEFAULT_MODE)
    if not current_user.is_authenticated:
        return DEFAULTS | defaults | currency_preferences(DEFAULTS)
    saved = DEFAULTS if example else travelers.profile(database(), current_user.user_id) or DEFAULTS
    favorites = library.favorite_ids(database(), current_user.user_id)
    return {
        **defaults,
        **currency_preferences(saved),
        "transport": saved.get("transport", DEFAULT_MODE),
        "favorite_ids": sorted(key for key in favorites if isinstance(key, int)),
        "budget": saved["budget"],
        "interests": saved["interests"],
    }


def profile_fields(form):
    return {
        "display_name": form.get("display_name", "").strip(),
        "bio": form.get("bio", "").strip(),
        "published": int(form.get("published") == "on"),
        "budget": form.get("budget", ""),
        "interests": list(dict.fromkeys(form.getlist("interests"))),
        **{key: form.get(key) for key in OPTIONS},
    }


def validation_error(fields):
    if not 1 <= len(fields["display_name"]) <= 50 or len(fields["bio"]) > 240:
        return "Use a name of 1–50 characters and a bio of at most 240 characters."
    budget = fields["budget"]
    if not (budget.isascii() and budget.isdecimal() and len(budget) <= 9):
        return "Enter a whole budget from 0 to 999999999 EGP."
    if not fields["interests"] or not set(fields["interests"]) <= {name.lower() for name in CATEGORIES}:
        return "Select at least one listed interest."
    if any(fields[key] not in choices for key, choices in OPTIONS.items()):
        return "Choose from the listed profile options."


@profiles.route("/profile", methods=["GET", "POST"])
@login_required
def edit():
    error = None
    if request.method == "POST":
        fields = profile_fields(request.form)
        error = validation_error(fields)
        if not error:
            travelers.save_profile(database(), current_user.user_id, fields)
            flash("Profile saved. Your next trip starts with these preferences.")
            return redirect(url_for(".edit"), 303)
    else:
        fields = travelers.profile(database(), current_user.user_id)
        if not fields:
            fields = dict(DEFAULTS, display_name=current_user.username)
    return render_template(
        "profile.html", title="Your profile", fields=fields, error=error,
        options=OPTIONS, categories=CATEGORIES,
    ), 400 if error else 200


@profiles.get("/travelers/<username>")
def public(username):
    traveler = travelers.public_profile(database(), username)
    if not traveler:
        abort(404)
    return render_template("profile.html", title=traveler["display_name"], traveler=traveler)
