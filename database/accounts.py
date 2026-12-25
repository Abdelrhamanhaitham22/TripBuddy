"""Account credentials and revocable login identifiers."""

import argparse
import re
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from database import DATABASE, connection


@dataclass(frozen=True, eq=False)
class User(UserMixin):
    id: str
    username: str
    role: str
    user_id: int


def lookup(path, session_id):
    with connection(path, "ro") as db:
        row = db.execute(
            "SELECT session_id, username, role, id FROM users WHERE session_id=?", (session_id,)
        ).fetchone()
    return User(*row) if row else None


def recovery_hash(code):
    return sha256(code.encode()).hexdigest()


def credentials(password, code):
    if not 15 <= len(password) <= 128 or not password.strip():
        raise ValueError("Use a password of 15 to 128 characters.")
    return generate_password_hash(password), recovery_hash(code), token_urlsafe(32)


def register(path, username, password):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        raise ValueError("Use 3 to 30 letters, numbers or underscores for your username.")
    code = token_urlsafe(24)
    fields = credentials(password, code)
    with connection(path, "rw") as db:
        inserted = db.execute("""
            INSERT INTO users(username, password_hash, recovery_hash, session_id)
            VALUES (?, ?, ?, ?) ON CONFLICT(username) DO NOTHING
        """, (username, *fields))
        if not inserted.rowcount:
            raise ValueError("That username is unavailable.")
    return code


def authenticate(path, username, password):
    with connection(path, "ro") as db:
        row = db.execute(
            "SELECT session_id, username, role, id, password_hash FROM users WHERE username=?",
            (username,),
        ).fetchone()
    if not row:
        # Keep an unknown username comparable in cost to a failed password check.
        generate_password_hash(password)
        return None
    return User(*row[:4]) if check_password_hash(row[4], password) else None


def reset_password(path, username, code, password):
    replacement = token_urlsafe(24)
    fields = credentials(password, replacement)
    with connection(path, "rw") as db:
        changed = db.execute("""
            UPDATE users SET password_hash=?, recovery_hash=?, session_id=?
            WHERE username=? AND recovery_hash=?
        """, (*fields, username, recovery_hash(code)))
        if not changed.rowcount:
            raise ValueError("Check your username and recovery code.")
    return replacement


def change_password(path, session_id, password):
    code = token_urlsafe(24)
    fields = credentials(password, code)
    with connection(path, "rw") as db:
        changed = db.execute("""
            UPDATE users SET password_hash=?, recovery_hash=?, session_id=? WHERE session_id=?
        """, (*fields, session_id))
        if not changed.rowcount:
            raise ValueError("Your session expired. Sign in again.")
    return code


def sign_out(path, session_id):
    with connection(path, "rw") as db:
        db.execute("UPDATE users SET session_id=? WHERE session_id=?",
                   (token_urlsafe(32), session_id))


def delete_account(path, session_id):
    with connection(path, "rw") as db:
        db.execute("DELETE FROM users WHERE session_id=?", (session_id,))


def set_role(path, username, role):
    with connection(path, "rw") as db:
        changed = db.execute(
            "UPDATE users SET role=?, session_id=? WHERE username=?",
            (role, token_urlsafe(32), username),
        )
        if not changed.rowcount:
            raise ValueError("Unknown username")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Assign a role from the hosting console.")
    parser.add_argument("username")
    parser.add_argument("role", choices=("user", "admin"))
    args = parser.parse_args()
    set_role(DATABASE, args.username, args.role)
