"""Bound password hashing work across sessions and application restarts."""

from hashlib import sha256
from time import time

from database import connection


def reserve_attempt(path, buckets):
    now = int(time())
    with connection(path, "rw") as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM auth_attempts WHERE expires<=?", (now,))
        for key, limit in buckets:
            bucket = sha256(key.encode()).hexdigest()
            updated = db.execute("""
                INSERT INTO auth_attempts VALUES (?, ?, 1)
                ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1 WHERE attempts < ?
            """, (bucket, now + 900, limit))
            if not updated.rowcount:
                return False
    return True
