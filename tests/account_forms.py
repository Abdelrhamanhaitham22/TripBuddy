import re

PASSWORD = "a test passphrase for travel"
LOGIN = {"username": "Cairo_1", "password": PASSWORD}


def post(client, path, **fields):
    page = client.get("/settings" if path == "/logout" else path)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
    assert token, page.status_code
    return client.post(path, data=dict(fields, csrf_token=token[1]))


def recovery_code(response):
    assert response.status_code == 200 and response.cache_control.no_store
    return re.search(r'<code dir="ltr">([^<]+)</code>', response.text)[1]
