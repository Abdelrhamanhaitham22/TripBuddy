from flask import Blueprint

from database.guide import cairo_directory, guide_entries

catalog = Blueprint("catalog", __name__, url_prefix="/api")


@catalog.get("/places")
def places():
    return cairo_directory()


@catalog.get("/attractions")
def attractions():
    return guide_entries()


@catalog.get("/hidden-gems")
def hidden_gems():
    return [place for place in guide_entries() if place["is_hidden_gem"]]
