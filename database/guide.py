import json
import sqlite3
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
        return json.loads(DIRECTORY.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GuideUnavailable("Cannot read the Cairo directory") from error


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
