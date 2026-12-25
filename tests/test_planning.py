import json
import sqlite3
from contextlib import closing
from html.parser import HTMLParser

import pytest

from app import create_app
from database.seed import GUIDE, seed


@pytest.fixture
def client(tmp_path):
    app = create_app()
    path = tmp_path / "guide.db"
    seed(path)
    app.config.update(TESTING=True, DATABASE=path)
    return app.test_client()


@pytest.mark.parametrize(("budget", "count"), [(239, 1), (240, 2)])
def test_transfer_allowance_limits_free_visits(client, budget, count):
    request = dict(budget=budget, available_hours=24, interests=list({
        place["category"] for place in client.get("/api/attractions").json if not place["entry_fee"]
    }), food_daily=200, lodging_nightly=500, per_transfer=40)
    plan = client.post("/api/plan", json=request).json
    assert len(plan["itinerary"]) == count
    assert plan["expenses"]["total"] == 200 + (count - 1) * 40


def test_unfilled_days_still_include_food_and_lodging(client):
    request = dict(days=3, budget=905, available_hours=6, interests=["nature"],
                   food_daily=100, lodging_nightly=200, per_transfer=50, extra_expenses=5)
    plan = client.post("/api/plan", json=request).json
    assert plan["expenses"] == dict(currency="EGP", food=300, lodging=400, entry_fees=200,
                                    transport=0, extra_expenses=5, total=905, remaining=0)


def test_health_confirms_guide_is_ready(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}
    assert response.cache_control.no_store


@pytest.mark.parametrize("days", [0, 8, True, 1.5, "2"])
def test_invalid_day_counts_are_rejected(client, days):
    request = dict(days=days, budget=1000, available_hours=6, interests=["history"])
    assert client.post("/api/plan", json=request).status_code == 400


def test_multiple_days_reset_transfers_and_share_a_single_budget(client):
    request = dict(days=3, budget=3000, extra_expenses=300, available_hours=4,
                   interests=["history", "culture", "architecture"])
    plan = client.post("/api/plan", json=request).json
    stops = plan["itinerary"]
    assert len({stop["id"] for stop in stops}) == len(stops) > 3
    for day in range(1, 4):
        visits = [stop for stop in stops if stop["day"] == day]
        assert visits[0]["travel_minutes"] == 0
        assert all(stop["travel_minutes"] > 0 for stop in visits[1:])
        assert sum(stop["duration_minutes"] + stop["travel_minutes"] for stop in visits) <= 240
    assert plan["total_minutes"] + plan["remaining_minutes"] == 720
    assert plan["expenses"]["total"] == 300 + sum(stop["entry_fee"] for stop in stops) <= 3000


def test_plan_request_limit_accepts_exact_size_and_rejects_one_more_byte(client):
    payload = b'{"budget":200,"available_hours":2,"interests":["nature"]}'
    client.application.config["PLAN_REQUEST_BYTES"] = len(payload)
    assert client.post("/api/plan", data=payload, content_type="application/json").status_code == 200
    oversized = client.post("/api/plan", data=payload + b" ", content_type="application/json")
    assert oversized.status_code == 413


@pytest.mark.parametrize("failure", ["missing", "empty", "corrupt", "incompatible"])
def test_unavailable_guide_reports_outage_without_creating_database(client, failure):
    path = client.application.config["DATABASE"]
    if failure == "missing":
        path.unlink()
    elif failure == "corrupt":
        path.write_bytes(b"unreadable guide")
    else:
        with closing(sqlite3.connect(path)) as db, db:
            if failure == "empty":
                db.execute("DELETE FROM attractions")
            else:
                db.execute("ALTER TABLE attractions DROP COLUMN opening_hours")

    responses = [
        client.get("/health"), client.get("/api/attractions"), client.get("/api/hidden-gems"),
        client.post("/api/plan", json={"budget": 200, "available_hours": 2, "interests": ["nature"]}),
    ]
    for response in responses:
        assert response.status_code == 503
        assert response.json["error"]
    if failure == "missing":
        assert not path.exists()


def test_all_starting_points_respect_limits_and_reconcile_totals(client):
    guide = client.get("/api/attractions").json
    preferences = {
        "budget": 750, "extra_expenses": 200, "available_hours": 6,
        "interests": sorted({place["category"] for place in guide}),
    }
    starts = set()
    for variation in range(len(guide)):
        plan = client.post("/api/plan", json=preferences | {"variation": variation}).json
        stops = plan["itinerary"]
        starts.add(stops[0]["id"])
        assert len({stop["id"] for stop in stops}) == len(stops)
        assert stops[0]["travel_minutes"] == 0
        assert all(stop["travel_minutes"] > 0 for stop in stops[1:])
        minutes = sum(stop["duration_minutes"] + stop["travel_minutes"] for stop in stops)
        assert minutes == plan["total_minutes"] <= 360
        assert plan["remaining_minutes"] == 360 - minutes
        cost = sum(stop["entry_fee"] for stop in stops) + 200
        assert cost == plan["expenses"]["total"] <= 750
        assert plan["expenses"]["remaining"] == 750 - cost
    assert starts == {place["id"] for place in guide}


class InterestChoices(HTMLParser):
    def __init__(self):
        super().__init__()
        self.categories = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "input" and attributes.get("name") == "interests":
            self.categories.append(attributes["value"])


def test_planner_offers_each_guide_category_once(client):
    choices = InterestChoices()
    choices.feed(client.get("/plan").get_data(as_text=True))
    categories = {place["category"] for place in client.get("/api/attractions").json}
    assert sorted(choices.categories) == sorted(categories)


def test_public_guide_exposes_only_flagged_places_as_gems(client):
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    assert client.get("/api/attractions").json == guide
    gems = client.get("/api/hidden-gems").json
    assert gems == [place for place in guide if place["is_hidden_gem"]]
    assert all(place["is_hidden_gem"] is True for place in gems)


@pytest.mark.parametrize("payload", [
    {"transport": []}, {"transport": "Plane"}, {"food_daily": True}, {"lodging_nightly": -1}, {"per_transfer": 0.5},
    {"food_daily": 101, "days": 2}, {"budget": 1000000000},
    [], {}, {"budget": -1}, {"budget": True}, {"budget": 10.5},
    {"available_hours": 0}, {"available_hours": 24.01}, {"available_hours": "2"},
    {"extra_expenses": -1}, {"extra_expenses": 201}, {"include_hidden_gems": "false"},
    {"interests": []}, {"interests": "culture"}, {"interests": [{}]},
    {"interests": ["nature", "unknown"]},
    {"variation": True}, {"variation": -1}, {"variation": 0.5},
])
def test_invalid_trip_returns_actionable_error(client, payload):
    if isinstance(payload, dict) and payload:
        payload = {"budget": 200, "available_hours": 2, "interests": ["nature"]} | payload
    response = client.post("/api/plan", json=payload)
    assert response.status_code == 400
    assert response.json["error"]


@pytest.mark.parametrize(("budget", "hours", "expected"), [
    (250, 1.5, [4]), (249, 1.5, []), (250, 1.49, []),
])
def test_park_needs_full_visit_time_and_admission_after_extras(client, budget, hours, expected):
    trip = client.post("/api/plan", json={
        "budget": budget, "available_hours": hours, "interests": ["nature"], "extra_expenses": 50,
    }).json
    assert [stop["id"] for stop in trip["itinerary"]] == expected
    assert bool(trip["message"]) == (not expected)


def test_zero_budget_still_allows_free_gem(client):
    response = client.post("/api/plan", json={
        "budget": 0, "available_hours": 24, "interests": ["architecture"],
    })
    assert response.cache_control.no_store
    trip = response.json
    assert [stop["id"] for stop in trip["itinerary"]] == [12]
    assert trip["expenses"]["total"] == 0
    assert trip["starting_options"] == 1


@pytest.mark.parametrize(("variation", "first"), [(0, 9), (1, 5), (2, 9)])
def test_routes_cycle_through_affordable_starts_with_gems_first(client, variation, first):
    trip = client.post("/api/plan", json={
        "budget": 130, "extra_expenses": 30, "available_hours": 1,
        "interests": ["history", "culture"], "include_hidden_gems": True,
        "variation": variation,
    }).json
    assert trip["starting_options"] == 2
    assert [stop["id"] for stop in trip["itinerary"]] == [first]
    assert trip["travel_minutes"] == 0


@pytest.mark.parametrize(("minutes", "budget", "ids"), [
    (195, 850, [9, 2]), (194, 850, [9, 14]), (195, 849, [9, 14]),
])
def test_gem_then_nearest_affordable_visit_including_transfer(client, minutes, budget, ids):
    trip = client.post("/api/plan", json={
        "budget": budget, "available_hours": minutes / 60, "extra_expenses": 200,
        "interests": ["history", "culture"], "include_hidden_gems": True,
    }).json
    assert [stop["id"] for stop in trip["itinerary"]] == ids
    guide = {place["id"]: place for place in client.get("/api/attractions").json}
    for stop in trip["itinerary"]:
        landmark = guide[stop["id"]]
        assert (stop["latitude"], stop["longitude"]) == (landmark["latitude"], landmark["longitude"])
    assert trip["travel_minutes"] == {2: 15, 14: 18}[ids[1]]
    assert trip["total_minutes"] == {2: 195, 14: 168}[ids[1]]
    assert trip["remaining_minutes"] == minutes - trip["total_minutes"]


def test_transport_selection_changes_which_visits_fit(client):
    request = dict(budget=650, available_hours=3.25, interests=["history", "culture"],
                   include_hidden_gems=True)
    taxi = client.post("/api/plan", json=dict(request, transport="Taxi")).json
    walking = client.post("/api/plan", json=dict(request, transport="Walking")).json
    leg = taxi["itinerary"][1]
    assert leg["id"] == 2 and leg["transfer"]["suggestion"] == "Walking"
    assert leg["travel_minutes"] == leg["transfer"]["options"]["Taxi"] <= 15
    assert leg["transfer"]["options"]["Walking"] > 15
    assert 2 not in [stop["id"] for stop in walking["itinerary"]]


def test_decimal_hours_preserve_whole_minutes_and_expense_breakdown(client):
    trip = client.post("/api/plan", json={
        "budget": 850, "available_hours": 2.05, "extra_expenses": 200,
        "interests": ["history", "history"],
    }).json
    assert [stop["id"] for stop in trip["itinerary"]] == [1]
    assert trip["remaining_minutes"] == 3
    assert trip["expenses"] == {
        "currency": "EGP", "entry_fees": 550, "extra_expenses": 200,
        "total": 750, "remaining": 100,
    }
