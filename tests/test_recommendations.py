from io import BytesIO
import json
import re
from unittest.mock import patch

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


@pytest.fixture
def recommend(client, tmp_path):
    path = tmp_path / "workers"
    path.write_text("a" * 32 + "\n" + "test-token-only-for-requests")
    client.application.config["WORKERS_FREE_FILE"] = path
    token = re.search(r'data-token="([^"]+)"', client.get("/assistant").text)[1]

    def compare(fields):
        return client.post("/api/recommendations", json=fields, headers={"X-CSRFToken": token})

    return compare


def provider(choice):
    message = {"content": json.dumps(choice)}
    return BytesIO(json.dumps({"choices": [{"message": message, "finish_reason": "stop"}]}).encode())


def test_choice_replays_a_verified_route_and_can_be_saved(signed_in, trip, recommend):
    trip.update(origin=6, service="restaurant", budget=1437)
    goal = "متاحف فنية"
    choice = {"index": 2, "reason": "فن", "expenses": {"total": 0}, "itinerary": []}
    with patch("services.assistant.urlopen", return_value=provider(choice)) as network:
        response = recommend(trip | dict(ai=True, goal=goal, bio="private detail"))
    messages = json.loads(network.call_args.args[0].data)["messages"]
    assert messages[1] == {"role": "user", "content": goal}
    for private in ("1437", "private detail", "latitude", "longitude"):
        assert private not in str(messages)
    trip["variation"] = 2
    original = signed_in.post("/api/plan", json=trip).json
    assert response.json == original | dict(selection="ai", variation=2, reason="فن")
    token = re.search(r'data-token="([^"]+)"', signed_in.get("/plan").text)[1]
    trip["stop_ids"] = [s["id"] for s in response.json["itinerary"]]
    assert signed_in.post("/api/trips", json=trip, headers={"X-CSRFToken": token}).status_code == 204


@pytest.mark.parametrize("choice", [
    {"index": -1}, {"index": 3}, {"index": False}, {"index": 1, "reason": "x" * 401}, [],
])
def test_unusable_ai_choice_preserves_local_route(client, trip, recommend, choice):
    trip["origin"] = 6
    if isinstance(choice, dict):
        choice.setdefault("reason", "ok")
    with patch("services.assistant.urlopen", return_value=provider(choice)):
        response = recommend(trip | dict(ai=True, goal="art"))
    original = client.post("/api/plan", json=trip).json
    assert response.json == original | dict(selection="unavailable", variation=0)


def test_cross_site_recommendations_cannot_consume_quota(client, trip, recommend):
    with patch("services.assistant.urlopen", side_effect=AssertionError("Unexpected inference")):
        assert client.post("/api/recommendations", json=trip | dict(ai=True, goal="art")).status_code == 400


@pytest.mark.parametrize("consent,goal", [("true", "art"), (True, " "), (True, "x" * 301)])
def test_invalid_consent_or_goal_blocks_inference(trip, recommend, consent, goal):
    with patch("services.assistant.urlopen", side_effect=AssertionError("Unexpected inference")):
        assert recommend(trip | dict(ai=consent, goal=goal)).status_code == 400


def test_chat_and_planner_share_a_quota(client, trip, recommend):
    token = re.search(r'data-token="([^"]+)"', client.get("/assistant").text)[1]
    replies = [provider({"index": 0, "reason": "art"}) for _ in range(8)]
    with patch("services.assistant.urlopen", side_effect=replies):
        for _ in range(7):
            chat = client.post("/api/assistant", json=dict(ai=True, question="art"), headers={"X-CSRFToken": token})
            assert chat.json["mode"] == "ai"
        assert recommend(trip | dict(ai=True, goal="x" * 300)).json["selection"] == "ai"
        assert recommend(trip | dict(ai=True, goal="art")).json["selection"] == "limited"


def test_single_affordable_route_skips_inference(trip, recommend):
    with patch("services.assistant.urlopen", side_effect=AssertionError("No choice needed")):
        response = recommend(trip | dict(ai=True, budget=0, goal="art"))
    assert response.json["selection"] == "single"
    assert response.json["expenses"]["total"] == 0
