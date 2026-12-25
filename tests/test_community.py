import re

import pytest

from account_forms import post
from database.seed import seed


@pytest.fixture
def writer(signed_in):
    seed(signed_in.application.config["DATABASE"])
    return signed_in


def test_public_recommendation_links_to_service_and_escapes_user_text(writer):
    place = "node/1241056159"
    body = "مكان جميل <script>alert(1)</script>"
    assert post(writer, "/community", kind="recommendation", place=place, body=body).status_code == 303
    guest = writer.application.test_client()
    page = guest.get("/community?kind=recommendation&place=" + place)
    assert page.status_code == 200 and page.cache_control.no_store
    assert "@Cairo_1" in page.text and "مكان جميل &lt;script&gt;" in page.text
    assert f'href="/places/{place}"' in page.text and "Remove post" not in page.text
    assert "مكان جميل" not in guest.get("/community?kind=tip").text
    assert "مكان جميل" not in guest.get("/community?place=1").text


def test_guest_with_valid_token_and_writer_without_token_cannot_publish(writer):
    guest = writer.application.test_client()
    draft = dict(kind="tip", body="Guest tip")
    token = re.search('name="csrf_token" value="([^"]+)"', guest.get("/login").text)[1]
    response = guest.post("/community", data=dict(draft, csrf_token=token))
    assert response.status_code == 302 and "/login" in response.location
    assert writer.post("/community", data=draft).status_code == 400
    assert "Guest tip" not in guest.get("/community").text


@pytest.mark.parametrize("kind,place,body", [
    ("unknown", "", "Test draft"), ("recommendation", "", "Test draft"),
    ("tip", "missing", "Test draft"), ("tip", "", "  "), ("tip", "", "س" * 1201),
], ids=["topic", "missing-place", "unknown-place", "blank", "too-long"])
def test_invalid_drafts_stay_private_and_keep_text_for_correction(writer, kind, place, body):
    response = post(writer, "/community", kind=kind, place=place, body=body)
    assert response.status_code == 400 and f">{body}</textarea>" in response.text
    assert "No posts here yet" in writer.get("/community").text


def test_posting_limit_allows_removal_but_prevents_seventh_post(writer):
    for index in range(6):
        assert post(writer, "/community", kind="experience", body=str(index) * 1200).status_code == 303
    assert post(writer, "/community", kind="tip", body="one more").status_code == 429
    page = writer.get("/community").text
    token = re.search('name="csrf_token" value="([^"]+)"', page)[1]
    remove = re.search('action="(/community/[0-9]+/remove)"', page)[1]
    assert writer.post(remove, data={"csrf_token": token}).status_code == 303
    assert "5" * 1200 not in writer.get("/community").text


def test_editing_a_service_review_replaces_the_public_rating_and_text(writer):
    key = "node/1241056159"
    path = "/community?kind=review&place=" + key
    assert "Write your review" in writer.get(path).text
    for rating, text in [(1, "Long queue"), (5, "زيارة جميلة <b>")]:
        response = post(writer, path, kind="review", place=key, rating=rating, body=text)
        assert response.status_code == 303
        assert "Edit your review" in writer.get(response.location).text
    guest = writer.application.test_client()
    page = guest.get(path).text
    assert "زيارة جميلة &lt;b&gt;" in page and "Long queue" not in page
    assert "5.0/5 · 1 review" in guest.get("/places/" + key).text
    assert "No reviews yet" in guest.get("/places/1").text


@pytest.mark.parametrize("place,rating", [("", "5"), ("1", "0"), ("1", "6"), ("1", "4.5")])
def test_review_requires_a_place_and_whole_star_rating(writer, place, rating):
    response = post(writer, "/community", kind="review", place=place, rating=rating, body="Invalid")
    assert response.status_code == 400
    assert "No posts here yet" in writer.get("/community").text


def test_place_question_gets_a_public_answer_from_another_traveler(writer):
    assert post(writer, "/community", kind="question", place="1", body="أفضل وقت؟").status_code == 303
    guest = writer.application.test_client()
    feed = guest.get("/community?kind=question&place=1").text
    path = re.search('href="(/community/questions/[0-9]+)"', feed)[1]
    assert "أفضل وقت؟" in feed and "0 answers" in feed
    other = writer.application.test_client()
    login = dict(username="LocalGuide", password="a different test passphrase")
    post(other, "/register", **login, confirm=login["password"])
    assert post(other, "/login", **login).status_code == 303
    assert post(other, path, body="Before <noon>").status_code == 303
    thread = guest.get(path)
    assert thread.cache_control.no_store and "Before &lt;noon&gt;" in thread.text
    assert "@LocalGuide" in thread.text and "@Cairo_1" in thread.text
    assert "Publish answer" not in thread.text and "Remove post" not in thread.text
    assert "1 answer" in guest.get("/community").text
    token = re.search('name="csrf_token" value="([^"]+)"', other.get(path).text)[1]
    removal = "/community/" + path.rsplit("/", 1)[1] + "/remove"
    assert other.post(removal, data={"csrf_token": token}).status_code == 404
    assert "Before &lt;noon&gt;" in guest.get(path).text


def test_tips_cannot_be_used_as_question_threads(writer):
    post(writer, "/community", kind="tip", body="Travel early")
    page = writer.get("/community").text
    number = re.search('action="/community/([0-9]+)/remove"', page)[1]
    token = re.search('name="csrf_token" value="([^"]+)"', page)[1]
    path = f"/community/questions/{number}"
    assert writer.get(path).status_code == 404
    assert writer.post(path, data={"csrf_token": token, "body": "Thanks"}).status_code == 404
