from html import escape, unescape

from database.seed import seed


def test_guest_guide_lists_current_places_without_private_links(client):
    seed(client.application.config["DATABASE"])
    page = client.get("/guide")
    assert page.status_code == 200
    assert 'href="/guide" aria-current="page"' in page.text
    assert 'href="/login"' in page.text and 'href="/saved"' not in page.text
    for place in client.get("/api/attractions").json:
        assert escape(place["name"]) in page.text


def test_signed_in_navigation_stays_available_across_sections(signed_in):
    seed(signed_in.application.config["DATABASE"])
    paths = ("/", "/plan", "/guide", "/assistant", "/community", "/profile", "/saved", "/settings")
    for path in paths:
        page = signed_in.get(path)
        assert page.status_code == 200 and page.cache_control.no_store
        nav = page.text.split("<nav ", 1)[1].split("</nav>", 1)[0]
        assert f'href="{path}" aria-current="page"' in nav
        assert nav.count('aria-current="page"') == 1
        for target in paths:
            assert f'href="{target}"' in nav


def test_guide_links_every_listing_to_its_map_and_shows_gem_tips(client):
    seed(client.application.config["DATABASE"])
    directory = client.get("/api/places").json
    page = unescape(client.get("/guide").text)
    assert directory["attribution"] in page
    assert directory["license"] in page
    for item in directory["listings"]:
        assert f'href="#{item["category"]}"' in page
        assert f'id="{item["category"]}"' in page
        assert f'href="https://www.openstreetmap.org/{item["id"]}">{item["name"]}' in page
        if item["is_hidden_gem"]:
            assert item["tip"] in page


def test_unavailable_guide_keeps_a_way_back_to_planner(client):
    page = client.get("/guide")
    assert page.status_code == 503 and "temporarily unavailable" in page.text
    assert 'href="/plan"' in page.text
