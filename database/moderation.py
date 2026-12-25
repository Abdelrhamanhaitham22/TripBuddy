import sqlite3

from database import connection
from database.community import PAGE_SIZE

REASONS = ("Spam or advertising", "Harassment", "Unsafe or misleading advice", "Private information", "Other")


def report(path, reporter, number, reason):
    if reason not in REASONS:
        raise ValueError("Invalid reason")
    with connection(path, "rw") as db:
        result = db.execute("""
            INSERT INTO reports(post_id, reporter, reason, revision)
            SELECT id, ?, ?, revision FROM posts WHERE id=? AND user_id<>?
            ON CONFLICT(post_id, reporter) DO NOTHING
        """, (reporter, reason, number, reporter))
        return bool(result.rowcount)


def queue(path, before):
    with connection(path, "ro") as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT p.*, username, COUNT(*) AS total, MAX(r.id) AS latest,
                   MIN(r.created) AS since, MIN(r.revision) < p.revision AS edited,
                   GROUP_CONCAT(DISTINCT reason) AS reasons
            FROM reports r JOIN posts p ON p.id=r.post_id JOIN users u ON u.id=p.user_id
            WHERE (? IS NULL OR p.id<?)
            GROUP BY p.id ORDER BY p.id DESC LIMIT ?
        """, (before, before, PAGE_SIZE + 1)).fetchall()
    cursor = rows[PAGE_SIZE - 1]["id"] if len(rows) > PAGE_SIZE else None
    return rows[:PAGE_SIZE], cursor


def resolve(path, actor, snapshot, decision):
    report_id, revision = snapshot
    if decision not in ("keep", "remove"):
        raise ValueError("Invalid decision")
    with connection(path, "rw") as db:
        db.execute("BEGIN IMMEDIATE")
        target = db.execute("""
            SELECT p.id FROM posts p JOIN reports r ON r.post_id=p.id
            WHERE r.id=? AND p.revision=? AND EXISTS (
                SELECT 1 FROM users WHERE id=? AND role='admin'
            ) AND r.id=(SELECT MAX(id) FROM reports WHERE post_id=p.id)
        """, (report_id, revision, actor)).fetchone()
        if not target:
            raise LookupError("Report changed or unavailable")
        if decision == "remove":
            db.execute("DELETE FROM posts WHERE id=?", target)
        else:
            db.execute("DELETE FROM reports WHERE post_id=?", target)
