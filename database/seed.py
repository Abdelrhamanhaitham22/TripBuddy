"""Load the curated guide with python -m database.seed."""

import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from database import DATABASE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUIDE = ROOT / "data" / "attractions.json"


def seed(database=DATABASE, guide=GUIDE):
    records = json.loads(guide.read_text(encoding="utf-8"))
    if not records or len({row["id"] for row in records}) != len(records):
        raise ValueError("Expected a nonempty guide with distinct IDs")

    with closing(sqlite3.connect(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute((HERE / "schema.sql").read_text(encoding="utf-8"))
        columns = [col[1] for col in db.execute("PRAGMA table_info(attractions)")]
        for row in records:
            if row.keys() != set(columns) or not all(str(v).strip() for v in row.values()):
                raise ValueError(f"Invalid fields for attraction {row['id']}")
            date.fromisoformat(row["verified_at"])
            if not isinstance(row["is_hidden_gem"], bool):
                raise ValueError("Expected boolean hidden gem flag")
            if not (ROOT / row["image_url"].lstrip("/")).is_file():
                raise ValueError(f"Missing artwork for {row['name']}")

        # This table is a snapshot of the guide. Roll back the whole refresh on error.
        db.execute("DELETE FROM attractions")
        placeholders = ", ".join(":" + column for column in columns)
        db.executemany(f"INSERT INTO attractions VALUES ({placeholders})", records)
        return db.execute(
            "SELECT count(*), sum(is_hidden_gem), sum(entry_fee = 0), "
            "count(DISTINCT category) FROM attractions"
        ).fetchone()


if __name__ == "__main__":
    total, gems, free, categories = seed()
    print(f"{total} stops, {gems} gems, {free} free, {categories} categories")
