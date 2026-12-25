import pytest

from app import create_app
from database.migrate import migrate
from account_forms import LOGIN, PASSWORD, post, recovery_code


@pytest.fixture
def client(tmp_path):
    app = create_app()
    app.config.update(DATABASE=tmp_path / "account.db", TESTING=True)
    migrate(app.config["DATABASE"])
    return app.test_client()


@pytest.fixture
def signed_in(client):
    recovery_code(post(client, "/register", **LOGIN, confirm=PASSWORD))
    assert post(client, "/login", **LOGIN).status_code == 303
    return client
