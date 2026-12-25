import json
import re
from collections import Counter

import pytest

from database.guide import DIRECTORY
from database.seed import seed


def test_broken_directory_reports_outage_but_keeps_planning_available(client, tmp_path, monkeypatch):
    seed(client.application.config["DATABASE"])
    damaged = tmp_path / "cairo.json"
    damaged.write_text('{"listings":', encoding="utf-8")
    monkeypatch.setattr("database.guide.DIRECTORY", damaged)
    for path in ("/health", "/api/places"):
        assert client.get(path).status_code == 503
    assert client.get("/api/attractions").status_code == 200


@pytest.mark.parametrize("damage", ["missing", "empty", "duplicate", "coordinates"])
def test_guide_replacement_detects_bad_data_and_recovers(client, tmp_path, monkeypatch, damage):
    seed(client.application.config["DATABASE"])
    path = tmp_path / "directory.json"
    original = DIRECTORY.read_text(encoding="utf-8")
    path.write_text(original, encoding="utf-8")
    monkeypatch.setattr("database.guide.DIRECTORY", path)
    assert client.get("/health").status_code == 200
    data = json.loads(original)
    row = data["listings"][0]
    data["listings"] = {"missing": [{}], "empty": [], "duplicate": [row, row],
                        "coordinates": [dict(row, latitude=91)]}[damage]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert client.get("/health").status_code == 503
    assert client.get("/nearby").status_code == 503
    path.write_text(original, encoding="utf-8")
    assert client.get("/health").status_code == 200


def test_directory_covers_cairo_without_changing_planner_stops(client):
    seed(client.application.config["DATABASE"])
    response = client.get("/api/places")
    assert response.status_code == 200
    data = response.json
    stops = client.get("/api/attractions").json
    assert data["attractions"] == stops
    listings = data["listings"]
    places = stops + listings
    assert len(places) >= 145
    assert sum(place["is_hidden_gem"] for place in places) >= 15
    assert len({place["name"].casefold() for place in places}) == len(places)
    counts = Counter(place["category"] for place in listings)
    for category in ("restaurant", "hotel", "cafe", "hospital", "pharmacy", "mall", "sight"):
        assert counts[category] >= 10


def test_listings_are_traceable_and_distinct(client):
    seed(client.application.config["DATABASE"])
    data = client.get("/api/places").json
    assert "OpenStreetMap" in data["attribution"]
    assert "odbl" in data["license"]
    listings = data["listings"]
    assert len({item["id"] for item in listings}) == len(listings)
    for item in listings:
        assert re.fullmatch(r"(node|way)/[1-9]\d*", item["id"])
        assert item["name"].strip()
        assert 29.98 < item["latitude"] < 30.13
        assert 31.21 < item["longitude"] < 31.46
        if item["is_hidden_gem"]:
            assert item["tip"].strip()
