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


MIGRATIONS = (initial_schema, guide_visibility)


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
