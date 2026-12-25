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
    token = re.search(r'data-token="([^"]+)"', client.get("/plan").text)[1]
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


def test_week_with_few_matches_keeps_free_days_when_saved(traveler):
    trip = dict(days=7, budget=1000, available_hours=6, interests=["nature"])
    stops = traveler.post("/api/plan", json=trip).json["itinerary"]
    trip["stop_ids"] = [stop["id"] for stop in stops]
    assert traveler.post("/api/trips", json=trip, headers=headers(traveler)).status_code == 204
    page = traveler.get("/saved").text
    assert stops[0]["name"] in page and "Day 7 - Free day" in page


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
    assert post(traveler, "/places/node/1241056159", action="add").status_code == 303
    post(traveler, "/settings", current_password=PASSWORD, action="delete", confirm_delete=LOGIN["username"])
    with connection(traveler.application.config["DATABASE"], "ro") as db:
        assert db.execute("SELECT count(*) FROM saved_trips").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM favorites").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM directory_favorites").fetchone() == (0,)


def test_detail_favorites_preserve_filters_and_sync_with_planner(traveler):
    link = "/places/1?q=museum"
    response = post(traveler, link, action="add")
    assert response.status_code == 303 and response.location == link
    assert 'data-favorites="[1]"' in traveler.get("/plan").text
    assert "Remove favorite" in traveler.get(link).text
    post(traveler, link, action="remove")
    assert 'data-favorites="[]"' in traveler.get("/plan").text


def test_directory_saves_are_private_and_retry_safe(traveler):
    link = "/places/node/1241056159"
    for _ in range(2):
        assert post(traveler, link, action="add").status_code == 303
    assert "Favorite places (1)" in traveler.get("/saved").text
    post(traveler, "/logout")
    assert "Sign in to add" in traveler.get(link).text
    other = dict(username="Another", password=PASSWORD)
    recovery_code(post(traveler, "/register", **other, confirm=PASSWORD))
    post(traveler, "/login", **other)
    assert "Add favorite" in traveler.get(link).text
    remove = "/saved" + link + "/remove"
    traveler.post(remove, headers=headers(traveler))
    post(traveler, "/logout")
    assert post(traveler, "/login?place=node/1241056159", **LOGIN).location == link
    detail = traveler.get(link)
    assert detail.cache_control.no_store and "Remove favorite" in detail.text
    assert f'href="{link}"' in traveler.get("/saved").text
    assert traveler.post(remove, headers=headers(traveler)).status_code == 303
    assert "Favorite places (0)" in traveler.get("/saved").text


def test_invalid_directory_writes_leave_collection_empty(traveler):
    link = "/places/node/1241056159"
    assert traveler.post(link, data={"action": "add"}).status_code == 400
    assert post(traveler, link, action="toggle").status_code == 400
    assert traveler.post("/places/way/0", headers=headers(traveler), data={"action": "add"}).status_code == 404
    assert "Favorite places (0)" in traveler.get("/saved").text


EDIT = "/saved/trips/1/edit"


@pytest.fixture
def saved_route(traveler):
    assert traveler.post("/api/trips", headers=headers(traveler), json=route(traveler)).status_code == 204
    return traveler


def changes(**overrides):
    return dict(days=2, daily_minutes=480, budget=3000, extras=100, revision=0,
                stop=["2", "1", "3"], day=["2", "1", "1"]) | overrides


def test_edit_reorders_days_reprices_and_rejects_stale_writes(saved_route):
    assert post(saved_route, EDIT, **changes()).status_code == 303
    stale = post(saved_route, EDIT, **changes(extras=500))
    assert stale.status_code == 400 and "trip changed" in stale.text
    page = saved_route.get("/saved").text
    places = {p["id"]: p for p in saved_route.get("/api/attractions").json}
    positions = [page.index(places[key]["name"]) for key in (1, 3, 2)]
    assert positions == sorted(positions)
    assert page.count("min transfer") == 1
    total = 100 + sum(places[key]["entry_fee"] for key in (1, 2, 3))
    assert f"{total} EGP" in page


@pytest.mark.parametrize("invalid", [
    {"food_daily": 1500}, {"per_transfer": 3000}, {"days": 1}, {"budget": 99}, {"daily_minutes": 1}, {"stop": ["1", "1", "3"]},
    {"stop": ["1", "2", "999"]}, {"stop": ["", "", ""]}, {"day": ["1"]},
])
def test_invalid_edit_preserves_the_original(saved_route, invalid):
    path = saved_route.application.config["DATABASE"]
    with connection(path, "ro") as db:
        original = db.execute("SELECT itinerary FROM saved_trips").fetchone()
    assert post(saved_route, EDIT, **changes(**invalid)).status_code == 400
    with connection(path, "ro") as db:
        assert db.execute("SELECT itinerary FROM saved_trips").fetchone() == original


def test_editor_rejects_another_traveler(saved_route):
    post(saved_route, "/logout")
    other = dict(username="Guest2", password=PASSWORD)
    recovery_code(post(saved_route, "/register", **other, confirm=PASSWORD))
    post(saved_route, "/login", **other)
    assert saved_route.get(EDIT).status_code == 404
    assert saved_route.post(EDIT, headers=headers(saved_route), data=changes()).status_code == 404
    assert sharing(saved_route, "share", 0).status_code == 400


def sharing(client, action, revision):
    return client.post("/saved/trips/1/sharing", headers=headers(client),
                       data=dict(action=action, revision=revision))


def share_link(client):
    assert sharing(client, "share", 0).status_code == 303
    return re.search(r'href="[^"]*(/shared/[^"]+)"', client.get("/saved").text)[1]


def test_guest_link_exposes_only_visits_and_can_be_revoked(saved_route):
    guest = saved_route.application.test_client()
    private = saved_route.get("/saved").text
    assert "/shared/" not in private
    assert "data-expenses=" in private and "Compare costs in" in private
    link = share_link(saved_route)
    page = guest.get(link)
    assert page.status_code == 200 and page.cache_control.no_store
    assert "Day 1" in page.text and "min transfer" in page.text
    assert LOGIN["username"] not in page.text and "Remaining" not in page.text
    assert "data-expenses=" not in page.text
    assert "Edit itinerary" not in page.text and "Remove trip" not in page.text
    assert sharing(saved_route, "revoke", 1).status_code == 303
    assert guest.get(link).status_code == 404
    assert sharing(saved_route, "share", 0).status_code == 400


@pytest.mark.parametrize("action", ["edit", "remove", "delete account"])
def test_changes_invalidate_links(saved_route, action):
    link = share_link(saved_route)
    if action == "edit":
        assert post(saved_route, EDIT, **changes(revision=1)).status_code == 303
    elif action == "remove":
        assert saved_route.post("/saved/trips/1/remove", headers=headers(saved_route)).status_code == 303
    else:
        post(saved_route, "/settings", current_password=PASSWORD, action="delete", confirm_delete=LOGIN["username"])
    assert saved_route.get(link).status_code == 404
