import json
from secrets import token_urlsafe

from database import connection

TRIP_LIMIT = 50


def favorite_ids(path, owner):
    with connection(path, "ro") as db:
        rows = db.execute("""
            SELECT attraction_id FROM favorites JOIN active_attractions ON attraction_id=id WHERE user_id=?
            UNION ALL
            SELECT listing_id FROM directory_favorites WHERE user_id=?
        """, (owner, owner))
        return {row[0] for row in rows}


def add_favorite(path, owner, place):
    with connection(path, "rw") as db:
        if isinstance(place, str):
            db.execute("INSERT OR IGNORE INTO directory_favorites VALUES (?, ?)", (owner, place))
            return
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM active_attractions WHERE id=?", (place,)).fetchone():
            raise ValueError("Place unavailable.")
        db.execute("INSERT OR IGNORE INTO favorites VALUES (?, ?)", (owner, place))


def remove_favorite(path, owner, place):
    with connection(path, "rw") as db:
        if isinstance(place, str):
            db.execute("DELETE FROM directory_favorites WHERE user_id=? AND listing_id=?", (owner, place))
            return
        db.execute("DELETE FROM favorites WHERE user_id=? AND attraction_id=?", (owner, place))


def saved_trips(path, owner):
    with connection(path, "ro") as db:
        rows = db.execute("""
            SELECT id, saved_at, itinerary, revision, share_token FROM saved_trips
            WHERE user_id=? ORDER BY id DESC
        """, (owner,))
        return [dict(id=key, date=date, revision=revision, share_token=token, **json.loads(plan))
                for key, date, plan, revision, token in rows]


def owned_trip(path, owner, trip_id):
    with connection(path, "ro") as db:
        row = db.execute("SELECT itinerary, revision FROM saved_trips WHERE id=? AND user_id=?",
                         (trip_id, owner)).fetchone()
        return dict(json.loads(row[0]), revision=row[1]) if row else None


def serialized(plan):
    return json.dumps(plan, sort_keys=True, ensure_ascii=False)


def update_trip(path, owner, trip_id, change):
    revision, plan = change
    with connection(path, "rw") as db:
        updated = db.execute("""
            UPDATE saved_trips SET itinerary=?, share_token=NULL, revision=revision+1, saved_at=CURRENT_TIMESTAMP
            WHERE id=? AND user_id=? AND revision=?
        """, (serialized(plan), trip_id, owner, revision))
        if not updated.rowcount:
            raise ValueError("This trip changed. Reopen it from Saved before editing.")


def save_trip(path, owner, plan):
    snapshot = serialized(plan)
    with connection(path, "rw") as db:
        db.execute("BEGIN IMMEDIATE")
        count, existing = db.execute("""
            SELECT count(*), max(itinerary=?) FROM saved_trips WHERE user_id=?
        """, (snapshot, owner)).fetchone()
        if existing:
            return
        if count >= TRIP_LIMIT:
            raise ValueError(f"Remove a trip before saving more than {TRIP_LIMIT}.")
        db.execute("INSERT INTO saved_trips(user_id, itinerary) VALUES (?, ?)", (owner, snapshot))


def shared_trip(path, token):
    with connection(path, "ro") as db:
        row = db.execute("SELECT itinerary FROM saved_trips WHERE share_token=?", (token,)).fetchone()
        return json.loads(row[0]) if row else None


def change_sharing(path, owner, trip_id, change):
    action, revision = change
    token = token_urlsafe(32) if action == "share" else None
    with connection(path, "rw") as db:
        updated = db.execute("""
            UPDATE saved_trips SET share_token=?, revision=revision+1
            WHERE id=? AND user_id=? AND revision=?
        """, (token, trip_id, owner, revision))
        if not updated.rowcount:
            raise ValueError("Trip missing or changed. Reopen Saved and try again.")


def delete_trip(path, owner, trip_id):
    with connection(path, "rw") as db:
        db.execute("DELETE FROM saved_trips WHERE user_id=? AND id=?", (owner, trip_id))
