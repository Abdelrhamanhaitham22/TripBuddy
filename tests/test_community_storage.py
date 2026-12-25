import pytest

from database import connection
from database.community import PAGE_SIZE, answer, answers, feed, own_review, publish, question, ratings, remove
from database.moderation import queue, report, resolve
from database.migrate import MIGRATIONS, migrate


@pytest.fixture
def authors(client):
    path = client.application.config["DATABASE"]
    with connection(path, "rw") as db:
        for name in ("author", "reader", "moderator"):
            db.execute("INSERT INTO users(username,password_hash,recovery_hash,session_id) VALUES (?,?,?,?)",
                       (name, "unused", name, name))
        db.execute("UPDATE users SET role='admin' WHERE username='moderator'")
    return path


def test_filtered_pages_keep_their_position_when_new_posts_arrive(authors):
    tip = dict(kind="tip", place="node/123", body="Use the side entrance")
    for number in range(PAGE_SIZE + 1):
        publish(authors, 1, dict(tip, body=str(number)))
    publish(authors, 1, dict(tip, kind="experience"))
    publish(authors, 1, dict(tip, place="1"))
    page, cursor = feed(authors, "tip", "node/123")
    assert [p["body"] for p in page] == [str(i) for i in range(PAGE_SIZE, 0, -1)]
    publish(authors, 1, tip)
    last, end = feed(authors, "tip", "node/123", cursor)
    assert [p["body"] for p in last] == ["0"] and end is None


def test_only_author_or_admin_can_remove_and_account_deletion_cleans_up(authors):
    for _ in range(3):
        publish(authors, 1, dict(kind="experience", place=None, body="A sunrise walk"))
    with pytest.raises(LookupError):
        remove(authors, 2, 1)
    remove(authors, 1, 2)
    remove(authors, 3, 3)
    assert [p["id"] for p in feed(authors)[0]] == [1]
    with connection(authors, "rw") as db:
        db.execute("DELETE FROM users WHERE username='author'")
    assert feed(authors) == ([], None)


def test_review_revisions_count_once_per_author_and_place(authors):
    review = dict(kind="review", place="1", rating=2, body="Very busy")
    publish(authors, 1, review)
    publish(authors, 2, review)
    publish(authors, 1, dict(review, rating=5, body="Quiet morning"))
    assert ratings(authors, "1") == (3.5, 2)
    assert own_review(authors, 1, "1")["body"] == "Quiet morning"
    assert ratings(authors, "2") == (None, 0)
    remove(authors, 3, 1)
    assert ratings(authors, "1") == (2, 1)


def test_answers_are_scoped_to_questions_and_removed_with_them(authors):
    publish(authors, 1, dict(kind="question", place=None, body="Which bus?"))
    answer(authors, 2, 1, "Try the metro")
    with pytest.raises(LookupError):
        answer(authors, 1, 2, "Nested reply")
    assert [row["replies"] for row in feed(authors)[0]] == [1]
    assert answers(authors, 1)[0][0]["username"] == "reader"
    remove(authors, 1, 1)
    assert question(authors, 1) is None and answers(authors, 1) == ([], None)


def test_upgrade_preserves_posts_and_never_reuses_deleted_ids(tmp_path):
    path = tmp_path / "previous.db"
    with connection(path, "rwc") as db:
        for upgrade in MIGRATIONS[:9]:
            upgrade(db)
        db.execute("PRAGMA user_version=9")
        db.execute("INSERT INTO users VALUES (1,'writer','unused','code','session','user')")
        db.execute("INSERT INTO posts(user_id,kind,body) VALUES (1,'tip','First'),(1,'tip','Gone')")
        db.execute("DELETE FROM posts WHERE id=2")
    migrate(path)
    publish(path, 1, dict(kind="question", place=None, body="Next?"))
    assert [(p["id"], p["body"]) for p in feed(path)[0]] == [(3, "Next?"), (1, "First")]


def test_dismissal_requires_admin_and_current_group_of_reports(authors):
    publish(authors, 1, dict(kind="tip", place=None, body="Bus directions"))
    assert not report(authors, 1, 1, "Other")
    assert report(authors, 2, 1, "Harassment")
    assert not report(authors, 2, 1, "Other")
    first = queue(authors, None)[0][0]
    with pytest.raises(LookupError):
        resolve(authors, 2, (first["latest"], 1), "remove")
    report(authors, 3, 1, "Other")
    with pytest.raises(LookupError):
        resolve(authors, 3, (first["latest"], 1), "keep")
    group = queue(authors, None)[0][0]
    assert group["total"] == 2 and set(group["reasons"].split(",")) == {"Harassment", "Other"}
    resolve(authors, 3, (group["latest"], 1), "keep")
    assert not queue(authors, None)[0] and feed(authors)[0][0]["body"] == "Bus directions"


def test_edited_review_requires_fresh_decision_and_removal_updates_rating(authors):
    review = dict(kind="review", place="1", rating=2, body="Busy")
    publish(authors, 1, review)
    report(authors, 2, 1, "Other")
    original = queue(authors, None)[0][0]
    publish(authors, 1, dict(review, body="Quiet"))
    with pytest.raises(LookupError):
        resolve(authors, 3, (original["latest"], original["revision"]), "remove")
    current = queue(authors, None)[0][0]
    assert current["edited"] and current["body"] == "Quiet"
    resolve(authors, 3, (current["latest"], current["revision"]), "remove")
    assert ratings(authors, "1") == (None, 0) and queue(authors, None) == ([], None)
