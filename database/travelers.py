import sqlite3

from database import connection


def profile(path, user_id):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM profiles WHERE user_id=?", (user_id,)).fetchone()
    if row:
        return dict(row, interests=row["interests"].split())


def public_profile(path, username):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        return db.execute("""
            SELECT username, display_name, avatar, bio FROM profiles JOIN users ON users.id=user_id
            WHERE username=? AND published=1
        """, (username,)).fetchone()


def save_profile(path, user_id, fields):
    with connection(path, "rw") as db:
        db.execute("""
            INSERT INTO profiles (user_id, display_name, avatar, bio, published, budget,
                                  interests, transport, language, currency)
            VALUES (:user_id, :display_name, :avatar, :bio, :published, :budget,
                    :interests, :transport, :language, :currency)
            ON CONFLICT(user_id) DO UPDATE SET
                display_name=excluded.display_name, avatar=excluded.avatar, bio=excluded.bio,
                published=excluded.published, budget=excluded.budget, interests=excluded.interests,
                transport=excluded.transport, language=excluded.language, currency=excluded.currency
        """, dict(fields, user_id=user_id, interests=" ".join(fields["interests"])))
