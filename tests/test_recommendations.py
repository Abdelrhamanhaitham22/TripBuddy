import pytest

from database.seed import seed
from services.planner import distance_km


@pytest.fixture
def trip(client):
    seed(client.application.config["DATABASE"])
    return dict(days=2, interests=["history", "culture"], available_hours=5, budget=1500)


@pytest.mark.parametrize("invalid", [
    {"origin": True}, {"origin": 999}, {"origin": None}, {"service": []}, {"service": "unknown"},
])
def test_unknown_personalization_is_rejected(client, trip, invalid):
    assert client.post("/api/plan", json=trip | invalid).status_code == 400


def test_landmark_ranks_eligible_stops_without_overriding_budget(client, trip):
    trip.update(origin=6, include_hidden_gems=True)
    route = client.post("/api/plan", json=trip).json
    assert route["itinerary"][0]["id"] == 6 and route["origin"]["km"] == 0
    free = client.post("/api/plan", json=trip | {"budget": 0}).json
    assert [stop["id"] for stop in free["itinerary"]] == [5]
    assert free["origin"]["km"] > 0


def test_optional_cafes_follow_each_days_last_stop_without_changing_costs(client, trip):
    original = client.post("/api/plan", json=trip).json
    route = client.post("/api/plan", json=trip | {"service": "cafe"}).json
    cafes = route.pop("services")
    assert route == original
    assert [visit["day"] for visit in cafes] == [1, 2]
    listings = client.get("/api/places").json["listings"]
    for cafe in cafes:
        stops = [stop for stop in route["itinerary"] if stop["day"] == cafe["day"]]
        assert cafe["after"] == stops[-1]["name"]
        options = [p for p in listings if p["category"] == "cafe"]
        nearest = min(options, key=lambda p: distance_km(stops[-1], p))
        assert cafe["id"] == nearest["id"]
        assert cafe["km"] == round(distance_km(stops[-1], nearest), 2)
        assert cafe["name"] in client.get(cafe["url"]).text
