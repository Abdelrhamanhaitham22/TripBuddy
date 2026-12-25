import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

from flask import current_app

from database import connection

DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "cairo.json"


class GuideUnavailable(Exception):
    """The requested guide data could not be loaded."""


def cairo_directory():
    return {**map_directory(), "attractions": guide_entries()}


def map_directory():
    try:
        info = DIRECTORY.stat()
        data = _load_directory(DIRECTORY, info.st_mtime_ns, info.st_size)
        return dict(data, listings=[row.copy() for row in data["listings"]])
    except (OSError, ValueError) as error:
        raise GuideUnavailable("Cannot read the Cairo directory") from error


@lru_cache(maxsize=1)
def _load_directory(path, modified_ns, size):
    # File metadata invalidates the cache when the hosted guide is replaced.
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not _has_text(data, ("attribution", "license", "extract_date")):
        raise GuideUnavailable("Missing directory attribution")
    rows = data.get("listings")
    if not isinstance(rows, list) or not rows or not all(map(_valid_listing, rows)):
        raise GuideUnavailable("Invalid Cairo listings")
    if len({row["id"] for row in rows}) != len(rows):
        raise GuideUnavailable("Duplicate Cairo listings")
    return data


def _has_text(row, keys):
    return all(isinstance(row.get(key), str) and row[key].strip() for key in keys)


def _valid_listing(row):
    if not isinstance(row, dict) or not _has_text(row, ("id", "name", "area", "category")):
        return False
    for key, maximum in (("latitude", 90), ("longitude", 180)):
        value = row.get(key)
        if type(value) not in (float, int) or not -maximum <= value <= maximum:
            return False
    return bool(re.fullmatch(r"(node|way)/[1-9][0-9]*", row["id"])
                and isinstance(row.get("is_hidden_gem"), bool)
                and isinstance(row.get("tip", ""), str))


def guide_entries():
    try:
        with connection(current_app.config["DATABASE"], "ro") as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("""
                SELECT id, name, category, description, latitude, longitude, entry_fee,
                       duration_minutes, is_hidden_gem, image_url, opening_hours,
                       visit_notes, source_url, coordinate_source, verified_at
                FROM active_attractions ORDER BY id
            """)
            guide = [dict(row, is_hidden_gem=bool(row["is_hidden_gem"])) for row in rows]
    except sqlite3.DatabaseError as error:
        raise GuideUnavailable("Cannot read the attraction database") from error
    if not guide:
        raise GuideUnavailable("No active attractions")
    return guide
