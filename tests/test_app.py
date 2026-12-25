from app import app, create_app
from config import Development


def test_homepage():
    client = app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert b"TripBuddy" in page.data and b"Cairo" in page.data
    assert client.get("/static/css/style.css").mimetype == "text/css"


def test_health():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_settings():
    assert not app.debug
    assert create_app(Development).config["TEMPLATES_AUTO_RELOAD"]


def test_private_files_are_not_served():
    client = app.test_client()
    for path in ("/config.py", "/.env", "/.git/config"):
        assert client.get(path).status_code == 404
