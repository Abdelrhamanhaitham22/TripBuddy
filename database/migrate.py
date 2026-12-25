"""Upgrade the local guide in a single transaction."""

from pathlib import Path

from database import DATABASE, connection


def initial_schema(db):
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    db.execute(schema)
    actual = db.execute("SELECT sql FROM sqlite_schema WHERE name='attractions'").fetchone()[0]
    expected = schema.replace("IF NOT EXISTS ", "").strip().rstrip(";")
    if actual.split() != expected.split():
        raise ValueError("Unrecognized legacy attractions schema")


def guide_visibility(db):
    db.execute("""CREATE TABLE inactive_attractions (
        attraction_id INTEGER PRIMARY KEY REFERENCES attractions(id)
    ) STRICT""")
    db.execute("""CREATE VIEW active_attractions AS
        SELECT * FROM attractions
        WHERE id NOT IN (SELECT attraction_id FROM inactive_attractions)""")


def accounts(db):
    db.execute("""CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL COLLATE NOCASE UNIQUE,
        password_hash TEXT NOT NULL,
        recovery_hash TEXT NOT NULL UNIQUE,
        session_id TEXT NOT NULL UNIQUE,
        role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin'))
    ) STRICT""")
    db.execute("""CREATE TABLE auth_attempts (
        bucket TEXT PRIMARY KEY,
        expires INTEGER NOT NULL,
        attempts INTEGER NOT NULL
    ) STRICT""")
    db.execute("CREATE INDEX attempts_expiry ON auth_attempts(expires)")


def profiles(db):
    db.execute("""CREATE TABLE profiles (
        user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        display_name TEXT NOT NULL,
        avatar TEXT NOT NULL,
        bio TEXT NOT NULL,
        published INTEGER NOT NULL CHECK(published IN (0,1)),
        budget INTEGER NOT NULL CHECK(budget >= 0),
        interests TEXT NOT NULL,
        transport TEXT NOT NULL,
        language TEXT NOT NULL,
        currency TEXT NOT NULL
    ) STRICT""")


def library(db):
    db.execute("""CREATE TABLE favorites (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        attraction_id INTEGER NOT NULL REFERENCES attractions(id),
        PRIMARY KEY(user_id, attraction_id)
    ) STRICT""")
    db.execute("""CREATE TABLE saved_trips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        itinerary TEXT NOT NULL
    ) STRICT""")
    db.execute("CREATE INDEX trips_owner ON saved_trips(user_id)")


def directory_favorites(db):
    db.execute("""CREATE TABLE directory_favorites (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        listing_id TEXT NOT NULL,
        PRIMARY KEY(user_id, listing_id)
    ) STRICT""")


def trip_revisions(db):
    db.execute("ALTER TABLE saved_trips ADD COLUMN revision INTEGER NOT NULL DEFAULT 0")


def trip_sharing(db):
    db.execute("ALTER TABLE saved_trips ADD COLUMN share_token TEXT")
    db.execute("CREATE UNIQUE INDEX trip_links ON saved_trips(share_token)")


def community(db):
    db.execute("""CREATE TABLE posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        kind TEXT NOT NULL CHECK(kind IN ('experience','tip','recommendation')),
        place TEXT,
        body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 1200),
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK(kind != 'recommendation' OR place IS NOT NULL)
    ) STRICT""")
    db.execute("CREATE INDEX posts_author ON posts(user_id)")
    db.execute("CREATE INDEX posts_place ON posts(place, id)")
    db.execute("CREATE INDEX posts_kind ON posts(kind, id)")


MIGRATIONS = (initial_schema, guide_visibility, accounts, profiles, library, directory_favorites,
              trip_revisions, trip_sharing, community)


def migrate(path=DATABASE):
    with connection(path, "rwc") as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if not 0 <= version <= len(MIGRATIONS):
            raise ValueError(f"Unsupported database version {version}")
        for number, upgrade in enumerate(MIGRATIONS[version:], version + 1):
            upgrade(db)
            db.execute(f"PRAGMA user_version = {number}")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken database references")


if __name__ == "__main__":
    migrate()
    print(f"Database at version {len(MIGRATIONS)}")
