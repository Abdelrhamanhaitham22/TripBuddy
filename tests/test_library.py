import re

import pytest

from account_forms import LOGIN, PASSWORD, post, recovery_code
from database import connection
from database.seed import seed
from database.library import TRIP_LIMIT


@pytest.fixture
def traveler(signed_in):
    seed(signed_in.application.config["DATABASE"])
    return signed_in


def headers(client):
    token = re.search(r'data-token="([^"]+)"', client.get("/").text)[1]
    return {"X-CSRFToken": token}


def route(client):
    trip = dict(budget=1500, available_hours=6, interests=["history", "culture"], variation=1)
    stops = client.post("/api/plan", json=trip).json["itinerary"]
    return dict(trip, stop_ids=[stop["id"] for stop in stops])


def test_private_saves_survive_logout_and_cannot_be_removed_by_another_user(traveler):
    trip = route(traveler)
    token = headers(traveler)
    for _ in range(2):
        assert traveler.post("/api/trips", headers=token, json=trip).status_code == 204
        assert traveler.post("/api/favorites/1", headers=token).status_code == 204
    post(traveler, "/logout")
    assert traveler.get("/saved").status_code == 302
    other = dict(username="Other", password=PASSWORD)
    recovery_code(post(traveler, "/register", **other, confirm=PASSWORD))
    post(traveler, "/login", **other)
    assert "Day trips (0)" in traveler.get("/saved").text
    traveler.post("/saved/trips/1/remove", headers=headers(traveler))
    traveler.delete("/api/favorites/1", headers=headers(traveler))
    post(traveler, "/logout")
    post(traveler, "/login", **LOGIN)
    page = traveler.get("/saved")
    assert page.cache_control.no_store
    assert "Day trips (1)" in page.text and "Favorite places (1)" in page.text
    assert traveler.post("/saved/trips/1/remove", headers=headers(traveler)).status_code == 303
    assert traveler.delete("/api/favorites/1", headers=headers(traveler)).status_code == 204
    empty = traveler.get("/saved").text
    assert "Day trips (0)" in empty and "Favorite places (0)" in empty


def test_unverified_saves_do_not_enter_collection(traveler):
    trip = route(traveler)
    assert traveler.post("/api/trips", json=trip).status_code == 400
    token = headers(traveler)
    assert traveler.post("/api/favorites/999", headers=token).status_code == 404
    trip["stop_ids"].reverse()
    assert traveler.post("/api/trips", json=trip, headers=token).status_code == 400
    assert "Day trips (0)" in traveler.get("/saved").text


def test_full_collection_accepts_retries_but_rejects_new_routes(traveler):
    token = headers(traveler)
    trip = route(traveler)
    for budget in range(1500, 1500 + TRIP_LIMIT):
        trip["budget"] = budget
        assert traveler.post("/api/trips", headers=token, json=trip).status_code == 204
    assert traveler.post("/api/trips", headers=token, json=trip).status_code == 204
    trip["budget"] += 1
    response = traveler.post("/api/trips", headers=token, json=trip)
    assert response.status_code == 400 and "Remove a trip" in response.json["error"]


def test_account_deletion_erases_both_collections(traveler):
    token = headers(traveler)
    assert traveler.post("/api/trips", json=route(traveler), headers=token).status_code == 204
    assert traveler.post("/api/favorites/1", headers=token).status_code == 204
    post(traveler, "/settings", current_password=PASSWORD, action="delete", confirm_delete=LOGIN["username"])
    with connection(traveler.application.config["DATABASE"], "ro") as db:
        assert db.execute("SELECT count(*) FROM saved_trips").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM favorites").fetchone() == (0,)
