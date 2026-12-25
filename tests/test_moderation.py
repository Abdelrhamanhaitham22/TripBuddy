import re

import pytest

from database import connection
from database.community import answer, publish
from database.seed import seed

QUEUE = "/community/reports"


@pytest.fixture
def reader(signed_in):
    path = signed_in.application.config["DATABASE"]
    seed(path)
    with connection(path, "rw") as db:
        db.execute("INSERT INTO users VALUES (2,'Writer','unused','code','other','user')")
    publish(path, 2, dict(kind="question", place=None, body="Which route?"))
    answer(path, 2, 1, "Try <north>")
    return signed_in


def submit(client, url, **fields):
    thread = client.get("/community/questions/1")
    token = re.search('name="csrf_token" value="([^"]+)"', thread.text)[1]
    return client.post(url, data=dict(fields, csrf_token=token))


def test_report_is_private_and_only_admin_can_decide(reader):
    guest = reader.application.test_client()
    thread = "/community/questions/1"
    assert "Report answer" not in guest.get(thread).text
    assert guest.get(QUEUE).status_code == 302
    form = re.search('action="(/community/[0-9]+/report)"', reader.get(thread).text.split("Try &lt;north&gt;")[1])
    assert reader.post(form[1], data={"reason": "Other"}).status_code == 400
    assert submit(reader, form[1], reason="Harassment").status_code == 303
    assert reader.get(QUEUE).status_code == 403
    assert submit(reader, QUEUE, latest=1, revision=1, decision="remove").status_code == 403
    assert "Harassment" not in guest.get(thread).text
    with connection(reader.application.config["DATABASE"], "rw") as db:
        db.execute("UPDATE users SET role='admin' WHERE username='Cairo_1'")
    page = reader.get(QUEUE)
    assert page.cache_control.no_store and "Harassment" in page.text
    assert "Try &lt;north&gt;" in page.text and "@Cairo_1" not in page.text.split("<h1>")[1]
    assert submit(reader, QUEUE, latest=1, revision=1, decision="bad").status_code == 400
    assert submit(reader, QUEUE, latest=1, revision=1, decision="remove").status_code == 303
    assert "No pending reports" in reader.get(QUEUE).text
    assert "No answers" in guest.get(thread).text


def test_report_limit_is_separate_from_publication(reader):
    path = "/community/1/report"
    assert submit(reader, path, reason="unlisted").status_code == 400
    for _ in range(5):
        assert submit(reader, path, reason="Other").status_code == 303
    blocked = submit(reader, path, reason="Other")
    assert blocked.status_code == 429 and "Reporting limit reached" in blocked.text
    assert submit(reader, "/community", kind="tip", body="Take water").status_code == 303
