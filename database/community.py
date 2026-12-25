import sqlite3

from database import connection

PAGE_SIZE = 12


def publish(path, author, post):
    with connection(path, "rw") as db:
        db.execute("""
            INSERT INTO posts(user_id, kind, place, body)
            VALUES (:author, :kind, :place, :body)
        """, dict(post, author=author))


def feed(path, kind="", place="", before=None):
    clauses = []
    parameters = []
    for condition, selection in (("kind=?", kind), ("place=?", place), ("posts.id<?", before)):
        if selection:
            clauses.append(condition)
            parameters.append(selection)
    where = " AND ".join(clauses) or "1"
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"""
            SELECT posts.id, user_id, username, kind, place, body, created
            FROM posts JOIN users ON users.id=posts.user_id
            WHERE {where} ORDER BY posts.id DESC LIMIT ?
        """, [*parameters, PAGE_SIZE + 1]).fetchall()
    cursor = rows[PAGE_SIZE - 1]["id"] if len(rows) > PAGE_SIZE else None
    return rows[:PAGE_SIZE], cursor


def remove(path, actor, post_id):
    with connection(path, "rw") as db:
        deleted = db.execute("""
            DELETE FROM posts WHERE id=? AND (user_id=? OR EXISTS (
                SELECT 1 FROM users WHERE id=? AND role='admin'
            ))
        """, (post_id, actor, actor))
        if not deleted.rowcount:
            raise LookupError("Post unavailable.")
