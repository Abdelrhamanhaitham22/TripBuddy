import pytest

from database import connection
from database.community import PAGE_SIZE, feed, publish, remove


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
