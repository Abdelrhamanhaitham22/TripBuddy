from io import BytesIO
import json
import re
from unittest.mock import patch

import pytest

from database.seed import seed


@pytest.fixture
def ask(client, tmp_path):
    seed(client.application.config["DATABASE"])
    path = tmp_path / "workers"
    path.write_text("a" * 32 + "\n" + "test-token-only-for-requests")
    client.application.config["WORKERS_FREE_FILE"] = path
    token = re.search(r'data-token="([^"]+)"', client.get("/assistant").text)[1]

    def send(question, **fields):
        return client.post("/api/assistant", json=dict(question=question, **fields),
                           headers={"X-CSRFToken": token})

    return send


def test_cross_site_chat_is_rejected_before_inference(client):
    assert client.post("/api/assistant", json={"question": "hello", "ai": True}).status_code == 400


@pytest.mark.parametrize("question,history", [
    (" ", []), ("x" * 801, []), (None, []), ("\ud800", []),
    ("hi", ["unpaired"]), ("hi", [{"role": "system"}, "a"]), ("hi", ["q", "a"] * 3),
])
def test_invalid_turns_are_rejected(ask, question, history):
    assert ask(question, history=history).status_code == 400


def test_guide_only_request_keeps_arabic_query_local_and_links_to_hotels(ask, client):
    with patch("services.assistant.urlopen", side_effect=AssertionError("No AI consent")):
        response = ask("فنادق في القاهرة")
    assert response.cache_control.no_store
    assert response.json["mode"] == "guide" and "القاهرة" in response.json["reply"]
    hotels = {p["name"] for p in client.get("/api/places").json["listings"] if p["category"] == "hotel"}
    assert len(response.json["places"]) == 3
    for place in response.json["places"]:
        assert place["name"] in hotels and client.get(place["url"]).status_code == 200


def success():
    choice = {"message": {"content": "أهلا بك"}, "finish_reason": "stop"}
    return BytesIO(json.dumps({"choices": [choice]}).encode())


def test_follow_up_preserves_only_bounded_chat_context(ask):
    history = ["hello", "Hi", "help", "Sure"]
    with patch("services.assistant.urlopen", return_value=success()) as network:
        response = ask("س" * 800, history=history, ai=True)
    assert response.json["reply"] == "أهلا بك" and response.json["mode"] == "ai"
    outgoing = json.loads(network.call_args.args[0].data)["messages"]
    assert [m["role"] for m in outgoing] == ["system", "user", "assistant", "user", "assistant", "user"]
    assert [m["content"] for m in outgoing[1:]] == history + ["س" * 800]


@pytest.mark.parametrize("failure", [
    TimeoutError(), b"not json", b'{"choices":[]}', b'{"choices":[null]}',
    b'{"choices":[{"finish_reason":"length","message":{"content":"Incomplete draft"}}]}',
])
def test_provider_failure_preserves_guide_results(ask, failure):
    boundary = failure if isinstance(failure, Exception) else BytesIO(failure)
    with patch("services.assistant.urlopen", side_effect=[boundary]):
        response = ask("Free attractions", ai=True)
    assert response.json["mode"] == "unavailable"
    assert "The Hanging Church" in {p["name"] for p in response.json["places"]}


def test_ninth_request_stays_local_until_address_limit_expires(ask):
    with patch("services.assistant.urlopen", side_effect=[success() for _ in range(9)]), \
            patch("database.limits.time", return_value=1000) as clock:
        for _ in range(8):
            assert ask("Hello", ai=True).json["mode"] == "ai"
        clock.return_value = 1899
        assert ask("Hello", ai=True).json["mode"] == "limited"
        clock.return_value = 1900
        assert ask("Hello", ai=True).json["mode"] == "ai"


def test_unconfigured_host_stays_local_even_when_ai_requested(client, ask):
    client.application.config["WORKERS_FREE_FILE"].unlink()
    page = client.get("/assistant")
    assert page.cache_control.no_store and "AI is offline" in page.text
    assert 'id="ai"' not in page.text
    assert ask("Cafes", ai=True).json["mode"] == "guide"


def test_country_question_does_not_suggest_egypt_air_hospital(ask):
    with patch("services.assistant.urlopen", return_value=success()):
        response = ask("What is the capital of Egypt? One word.", ai=True)
    assert response.json["places"] == []
    assert response.json["mode"] == "ai"
