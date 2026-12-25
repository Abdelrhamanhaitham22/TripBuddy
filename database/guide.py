import sqlite3

from flask import current_app

from database import connection


class GuideUnavailable(Exception):
    """The guide cannot supply attractions for planning."""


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
