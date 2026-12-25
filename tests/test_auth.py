import re

import pytest

from app import create_app
from database.migrate import migrate

PASSWORD = "a test passphrase for travel"
LOGIN = {"username": "Cairo_1", "password": PASSWORD}


@pytest.fixture
def client(tmp_path):
    app = create_app()
    app.config.update(DATABASE=tmp_path / "account.db", TESTING=True)
    migrate(app.config["DATABASE"])
    return app.test_client()


def post(client, path, **fields):
    page = client.get("/settings" if path == "/logout" else path)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
    assert token, page.status_code
    return client.post(path, data=dict(fields, csrf_token=token[1]))


def recovery_code(response):
    assert response.status_code == 200 and response.cache_control.no_store
    return re.search(r'<code dir="ltr">([^<]+)</code>', response.text)[1]


@pytest.fixture
def registered(client):
    return recovery_code(post(client, "/register", **LOGIN, confirm=PASSWORD, role="admin"))


@pytest.mark.parametrize("path", ["/register", "/login", "/recover-account", "/settings", "/logout"])
def test_account_posts_reject_missing_token(client, path):
    response = client.post(path, data=LOGIN)
    assert response.status_code == 400 and "Form expired" in response.text


def test_remember_cookie_restores_login_until_explicit_logout(client, registered):
    assert 'href="/login"' in client.get("/").text
    assert client.get("/login").cache_control.no_store
    assert client.get("/settings").status_code == 302
    response = post(client, "/login", **LOGIN, remember="on")
    assert response.status_code == 303
    cookie = client.get_cookie("remember_token")
    assert cookie.secure and cookie.http_only and cookie.same_site == "Lax"
    client.delete_cookie("session")
    assert 'href="/settings"' in client.get("/").text
    settings = client.get("/settings")
    assert "Cairo_1" in settings.text and "· user" in settings.text
    assert post(client, "/logout").status_code == 303
    assert client.get_cookie("remember_token") is None
    client.set_cookie("remember_token", cookie.value)
    assert client.get("/settings").status_code == 302


def test_recovery_revokes_another_browser_and_rejects_replay(client, registered):
    post(client, "/login", **LOGIN)
    other = client.application.test_client()
    fields = dict(username="Cairo_1", code=registered, password="p" * 20, confirm="p" * 20)
    assert recovery_code(post(other, "/recover-account", **fields)) != registered
    assert client.get("/settings").status_code == 302
    assert post(other, "/recover-account", **fields).status_code == 400
    assert post(other, "/login", **LOGIN).status_code == 401
    assert post(other, "/login", username="Cairo_1", password="p" * 20).status_code == 303


def test_password_change_requires_current_secret_and_replaces_recovery(client, registered):
    post(client, "/login", **LOGIN)
    fields = dict(password="new" * 6, confirm="new" * 6)
    assert post(client, "/settings", current_password="wrong", **fields).status_code == 403
    assert recovery_code(post(client, "/settings", current_password=PASSWORD, **fields)) != registered
    assert client.get("/settings").status_code == 302
    assert post(client, "/recover-account", username="Cairo_1", code=registered, **fields).status_code == 400
    assert post(client, "/login", username="Cairo_1", password=fields["password"]).status_code == 303


def test_delete_requires_exact_username_and_password(client, registered):
    post(client, "/login", **LOGIN)
    fields = dict(action="delete", confirm_delete="Cairo_1")
    assert post(client, "/settings", current_password="wrong", **fields).status_code == 403
    assert post(client, "/settings", current_password=PASSWORD, action="delete").status_code == 400
    assert post(client, "/settings", current_password=PASSWORD, **fields).status_code == 303
    assert post(client, "/login", **LOGIN).status_code == 401


def test_login_limit_persists_across_browser_sessions(client):
    for _ in range(8):
        assert post(client, "/login", **LOGIN).status_code == 401
    other = client.application.test_client()
    assert post(other, "/login", username="CAIRO_1", password="wrong").status_code == 429


def test_registration_confirmation_required(client):
    assert post(client, "/register", **LOGIN, confirm="different").status_code == 400
    assert post(client, "/login", **LOGIN).status_code == 401
