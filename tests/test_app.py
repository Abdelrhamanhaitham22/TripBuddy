from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from app import app, create_app
from config import Development


class PageAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        for name, link in attrs:
            if name in {"href", "src"} and not link.startswith("#"):
                self.urls.add(link.split("#")[0])


def planner_assets(page):
    assets = PageAssets()
    assets.feed(page.get_data(as_text=True))
    assets.urls.difference_update({"/", "/plan", "/guide", "/assistant", "/community", "/login", "https://www.exchangerate-api.com"})
    assert assets.urls
    return assets.urls


def test_only_current_asset_urls_are_cached_long_term():
    client = app.test_client()
    page = client.get("/plan")
    assert page.cache_control.no_cache
    for url in planner_assets(page):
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
    for url in planner_assets(client.get("/plan")):
        with client.get(url) as response:
            assert response.cache_control.no_cache
            assert not response.cache_control.immutable


def test_home_leads_to_planner_and_editable_example(client):
    page = client.get("/").text
    assert 'href="/" aria-current="page">Home' in page
    assert 'href="/plan"' in page and 'href="/plan?example=cairo"' in page
    assert 'id="planner"' not in page
    planner = client.get("/plan").text
    assert 'id="planner"' in planner and 'data-example' not in planner
    example = client.get("/plan?example=cairo").text
    assert 'data-example' in example and 'value="200"' in example


def test_homepage():
    client = app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert b"TripBuddy" in page.data and b"Cairo" in page.data
    assert client.get("/static/css/style.css").mimetype == "text/css"


def test_public_demo_has_portable_media_and_a_live_planner_link():
    client = app.test_client()
    page = client.get("/demo", follow_redirects=True)
    assert page.status_code == 200
    links = PageAssets()
    links.feed(page.get_data(as_text=True))
    assert "https://abdelrahman22.pythonanywhere.com/" in links.urls
    assert {"qr.png", "walkthrough.mp4"} <= links.urls
    for link in links.urls:
        if urlsplit(link).scheme:
            continue
        assert not link.startswith("/")
        with client.get(urljoin(page.request.path, link)) as resource:
            assert resource.status_code == 200
            assert resource.content_length > 0


def test_settings():
    assert not app.debug
    assert create_app(Development).config["TEMPLATES_AUTO_RELOAD"]


def test_private_files_are_not_served():
    client = app.test_client()
    for path in ("/config.py", "/.env", "/.git/config"):
        assert client.get(path).status_code == 404
