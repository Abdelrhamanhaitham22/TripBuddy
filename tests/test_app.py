from html.parser import HTMLParser
from urllib.parse import urlsplit

from app import app, create_app
from config import Development


class PageAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "link", "use"}:
            url = dict(attrs)["src" if tag == "script" else "href"]
            self.urls.add(url.split("#")[0])


def test_only_current_asset_urls_are_cached_long_term():
    client = app.test_client()
    page = client.get("/")
    assert page.cache_control.no_cache
    assets = PageAssets()
    assets.feed(page.get_data(as_text=True))
    assert assets.urls
    for url in assets.urls:
        with client.get(url) as current:
            assert current.status_code == 200
            if urlsplit(url).path.endswith(".js"):
                # Windows can register .js as plain text, which browsers reject with nosniff.
                assert current.mimetype in {"text/javascript", "application/javascript"}
                assert current.headers["X-Content-Type-Options"] == "nosniff"
            assert current.cache_control.immutable
            assert current.cache_control.max_age > 0
        path = urlsplit(url).path
        for unverified in (path, path + "?v=old"):
            with client.get(unverified) as response:
                assert response.cache_control.no_cache


def test_development_assets_do_not_require_restart_after_edits():
    client = create_app(Development).test_client()
    assets = PageAssets()
    assets.feed(client.get("/").get_data(as_text=True))
    assert assets.urls
    for url in assets.urls:
        with client.get(url) as response:
            assert response.cache_control.no_cache
            assert not response.cache_control.immutable


def test_homepage():
    client = app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert b"TripBuddy" in page.data and b"Cairo" in page.data
    assert client.get("/static/css/style.css").mimetype == "text/css"


def test_settings():
    assert not app.debug
    assert create_app(Development).config["TEMPLATES_AUTO_RELOAD"]


def test_private_files_are_not_served():
    client = app.test_client()
    for path in ("/config.py", "/.env", "/.git/config"):
        assert client.get(path).status_code == 404
