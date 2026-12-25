"""TripBuddy's curated Cairo guide."""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE = Path(__file__).resolve().with_name("tripbuddy.db")


@contextmanager
def connection(path, mode):
    uri = path.resolve().as_uri() + "?mode=" + mode
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
