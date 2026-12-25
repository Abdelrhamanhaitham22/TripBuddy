import json
import sqlite3
from contextlib import closing
from xml.etree import ElementTree

import pytest

from app import app, create_app
from database import connection
from database.seed import DATABASE, GUIDE, seed


def test_guide_is_repeatable(tmp_path, monkeypatch):
    assert app.config["DATABASE"] == DATABASE
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "sample.db"
    for _ in range(2):
        assert seed(path) == (15, 4, 4, 6)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute("SELECT * FROM attractions ORDER BY id")]
    assert rows == json.loads(GUIDE.read_text(encoding="utf-8"))
    for row in rows:
        assert 29.95 < row["latitude"] < 30.15
        assert 31.15 < row["longitude"] < 31.35
        assert all(row[key].startswith("https://") for key in ("source_url", "coordinate_source"))
        image = app.test_client().get(row["image_url"])
        assert image.mimetype == "image/svg+xml"
        assert ElementTree.fromstring(image.data).tag.endswith("svg")
        image.close()


def test_failed_refresh_rolls_back(tmp_path):
    path = tmp_path / "sample.db"
    seed(path)
    bad = tmp_path / "bad.json"
    rows = json.loads(GUIDE.read_text(encoding="utf-8"))
    rows[0]["name"] = "Uncommitted change"
    rows[-1]["entry_fee"] = -1
    bad.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(sqlite3.IntegrityError):
        seed(path, bad)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM attractions").fetchone() == (15,)
        assert db.execute("SELECT name FROM attractions WHERE id=1").fetchone() == ("Egyptian Museum",)


def test_refresh_hides_omitted_places_without_losing_links(tmp_path):
    path = tmp_path / "guide.db"
    seed(path)
    with connection(path, "rw") as db:
        db.execute("CREATE TABLE saved (place INTEGER REFERENCES attractions(id) ON DELETE CASCADE)")
        db.execute("INSERT INTO saved VALUES (1), (2)")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO saved VALUES (999)")

    guide = tmp_path / "update.json"
    first = json.loads(GUIDE.read_text(encoding="utf-8"))[0]
    first["entry_fee"] = 42
    guide.write_text(json.dumps([first]), encoding="utf-8")
    assert seed(path, guide)[0] == 1
    site = create_app()
    site.config["DATABASE"] = path
    client = site.test_client()
    assert client.get("/api/attractions").json == [first]
    with connection(path, "ro") as db:
        assert db.execute("SELECT place FROM saved ORDER BY place").fetchall() == [(1,), (2,)]
    seed(path)
    assert client.get("/api/attractions").json == json.loads(GUIDE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("invalid_id", [True, "1", 1.0, 0, None, 2])
def test_ambiguous_or_duplicate_ids_cannot_replace_places(tmp_path, invalid_id):
    rows = json.loads(GUIDE.read_text(encoding="utf-8"))
    rows[0]["id"] = invalid_id
    guide = tmp_path / "invalid.json"
    guide.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError):
        seed(tmp_path / "sample.db", guide)
