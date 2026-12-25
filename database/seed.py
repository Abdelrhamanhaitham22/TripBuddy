"""Load the curated guide with python -m database.seed."""

import json
from datetime import date
from pathlib import Path

from database import DATABASE, connection
from database.migrate import migrate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUIDE = ROOT / "data" / "attractions.json"


def guide_records(guide, columns):
    records = json.loads(guide.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("Expected a nonempty guide")
    seen = set()
    for row in records:
        validate_record(row, columns)
        if row["id"] in seen:
            raise ValueError("Duplicate attraction ID")
        seen.add(row["id"])
    return records


def validate_record(row, columns):
    if not isinstance(row, dict) or row.keys() != set(columns):
        raise ValueError("Invalid attraction fields")
    if type(row["id"]) is not int or row["id"] <= 0:
        raise ValueError("Expected a positive integer attraction ID")
    if any(field is None or not str(field).strip() for field in row.values()):
        raise ValueError(f"Missing field for attraction {row['id']}")
    date.fromisoformat(row["verified_at"])
    if not isinstance(row["is_hidden_gem"], bool):
        raise ValueError("Expected boolean hidden gem flag")
    artwork = (ROOT / row["image_url"].lstrip("/")).resolve()
    if not artwork.is_relative_to(ROOT / "static") or not artwork.is_file():
        raise ValueError(f"Missing artwork for {row['name']}")


def refresh(db, columns, records):
    placeholders = ", ".join(":" + column for column in columns)
    updates = ", ".join(f"{col}=excluded.{col}" for col in columns if col != "id")
    db.executemany(
        f"INSERT INTO attractions VALUES ({placeholders}) ON CONFLICT(id) DO UPDATE SET {updates}",
        records,
    )
    db.execute("INSERT OR IGNORE INTO inactive_attractions SELECT id FROM attractions")
    db.executemany("DELETE FROM inactive_attractions WHERE attraction_id=:id", records)


def seed(database=DATABASE, guide=GUIDE):
    migrate(database)
    with connection(database, "rw") as db:
        db.execute("BEGIN IMMEDIATE")
        columns = [col[1] for col in db.execute("PRAGMA table_info(attractions)")]
        refresh(db, columns, guide_records(guide, columns))
        return db.execute(
            "SELECT count(*), sum(is_hidden_gem), sum(entry_fee = 0), "
            "count(DISTINCT category) FROM active_attractions"
        ).fetchone()


if __name__ == "__main__":
    total, gems, free, categories = seed()
    print(f"{total} stops, {gems} gems, {free} free, {categories} categories")
