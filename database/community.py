import sqlite3

from database import connection

PAGE_SIZE = 12


def publish(path, author, post):
    with connection(path, "rw") as db:
        db.execute("""
            INSERT INTO posts(user_id, kind, place, body, rating)
            VALUES (:author, :kind, :place, :body, :rating)
            ON CONFLICT(user_id,place) WHERE kind='review' DO UPDATE SET
                rating=excluded.rating, body=excluded.body, created=CURRENT_TIMESTAMP,
                revision=revision+1
        """, dict(post, author=author, rating=post.get("rating")))


def ratings(path, place):
    with connection(path, "ro") as db:
        return db.execute("""
            SELECT ROUND(AVG(rating),1), COUNT(*) FROM posts WHERE place=? AND kind='review'
        """, (place,)).fetchone()


def own_review(path, author, place):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        return db.execute("""
            SELECT rating, body FROM posts WHERE user_id=? AND place=? AND kind='review'
        """, (author, place)).fetchone()


def answer(path, author, question, body):
    with connection(path, "rw") as db:
        inserted = db.execute("""
            INSERT INTO posts(user_id,kind,question_id,body)
            SELECT ?, 'answer', id, ? FROM posts WHERE id=? AND kind='question'
        """, (author, body, question))
        if not inserted.rowcount:
            raise LookupError("Question unavailable.")


def question(path, number):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        return db.execute("""
            SELECT posts.id, user_id, username, place, body, created
            FROM posts JOIN users ON users.id=posts.user_id WHERE posts.id=? AND kind='question'
        """, (number,)).fetchone()


def feed(path, kind="", place="", before=None):
    clauses = ["question_id IS NULL"]
    parameters = []
    for condition, selection in (("kind=?", kind), ("place=?", place), ("posts.id<?", before)):
        if selection:
            clauses.append(condition)
            parameters.append(selection)
    return _page(path, " AND ".join(clauses), parameters)


def answers(path, number, before=None):
    if before:
        return _page(path, "question_id=? AND posts.id<?", [number, before])
    return _page(path, "question_id=?", [number])


def _page(path, where, parameters):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"""
            SELECT posts.id, user_id, username, kind, place, body, created, rating,
                (SELECT count(*) FROM posts child WHERE child.question_id=posts.id) AS replies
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
