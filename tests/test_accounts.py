import pytest

from database import connection
from database.accounts import authenticate, lookup, register, reset_password, set_role
from database.limits import reserve_attempt
from database.migrate import migrate


@pytest.fixture
def path(tmp_path):
    database = tmp_path / "accounts.db"
    migrate(database)
    return database


def test_case_insensitive_duplicate_cannot_replace_credentials(path):
    password = "a long test password"
    code = register(path, "Nour", password)
    with pytest.raises(ValueError, match="unavailable"):
        register(path, "nour", "different test password")
    user = authenticate(path, "NOUR", password)
    assert (user.username, user.role) == ("Nour", "user")
    with connection(path, "ro") as db:
        hashes = db.execute("SELECT password_hash, recovery_hash FROM users").fetchone()
        assert password not in hashes[0] and code not in hashes[1]


@pytest.mark.parametrize("length", [14, 129])
def test_invalid_password_length_does_not_create_account(path, length):
    with pytest.raises(ValueError, match="password"):
        register(path, "Nour", "x" * length)
    with connection(path, "ro") as db:
        assert db.execute("SELECT count(*) FROM users").fetchone() == (0,)


def test_one_use_recovery_revokes_sessions_and_rotates_code(path):
    code = register(path, "Nour", "a" * 15)
    user = authenticate(path, "Nour", "a" * 15)
    new_code = reset_password(path, "Nour", code, "b" * 128)
    assert lookup(path, user.id) is None
    with pytest.raises(ValueError, match="recovery code"):
        reset_password(path, "Nour", code, "c" * 15)
    assert authenticate(path, "Nour", "b" * 128)
    reset_password(path, "Nour", new_code, "d" * 20)
    assert authenticate(path, "Nour", "d" * 20)


def test_console_role_change_requires_new_login(path):
    register(path, "Nour", "a" * 15)
    user = authenticate(path, "Nour", "a" * 15)
    set_role(path, "Nour", "admin")
    assert lookup(path, user.id) is None
    assert authenticate(path, "Nour", "a" * 15).role == "admin"


def test_attempt_window_expires_and_does_not_block_other_buckets(path):
    assert reserve_attempt(path, [("first", 1)])
    assert not reserve_attempt(path, [("first", 1)])
    assert reserve_attempt(path, [("second", 1)])
    with connection(path, "rw") as db:
        db.execute("UPDATE auth_attempts SET expires=0")
    assert reserve_attempt(path, [("first", 1)])
