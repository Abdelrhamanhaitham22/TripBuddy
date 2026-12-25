from html import unescape

import pytest

from database.seed import seed


@pytest.fixture
def guide(client):
    seed(client.application.config["DATABASE"])
    return client


def test_search_combines_area_category_and_accent_insensitive_words(guide):
    page = guide.get("/guide", query_string=dict(q="RICHE cafe", area="Downtown", category="cafe"))
    assert "Café Riche" in page.text and "Groppi" not in page.text
    assert "Egyptian Museum" not in page.text
    assert "Back to top" in page.text
    assert "No places match" in guide.get("/guide?q=riche&area=Zamalek").text


def test_free_filter_excludes_unknown_costs_and_paid_stops(guide):
    page = guide.get("/guide?max_fee=0")
    assert "4 places" in page.text and "The Hanging Church" in page.text
    assert "Egyptian Museum" not in page.text and "Café Riche" not in page.text
    assert guide.get("/guide?max_fee=-1").status_code == 400


def test_gems_include_both_collections_and_preserve_search_on_return(guide):
    page = guide.get("/guide?gems=1")
    assert "15 places" in page.text and "Gayer-Anderson Museum" in page.text
    link = "/places/node/1241056159?gems=1"
    assert f'href="{link}"' in page.text
    detail = guide.get(link)
    assert 'href="/guide?gems=1"' in detail.text
    assert "House of Zaynab Khatun" in detail.text and "carved wooden screens" in detail.text
    assert "Free" not in detail.text


def test_every_directory_link_opens_the_matching_place(guide):
    directory = guide.get("/api/places").json
    page = guide.get("/guide").text
    for item in directory["attractions"] + directory["listings"]:
        link = f'/places/{item["id"]}'
        assert f'href="{link}"' in page
        detail = guide.get(link)
        assert detail.status_code == 200
        assert f'<h1>{item["name"]}</h1>' in unescape(detail.text)
        assert str(item["latitude"]) in detail.text
    assert guide.get("/places/way/0").status_code == 404


def test_nearby_offers_the_full_directory_even_after_a_filtered_search(guide):
    assert 'href="/nearby"' in guide.get("/guide?category=cafe").text
    page = guide.get("/nearby")
    directory = guide.get("/api/places").json
    for place in directory["attractions"] + directory["listings"]:
        assert f'value="/places/{place["id"]}" data-category="{place["category"]}"' in page.text
        assert f'data-latitude="{place["latitude"]}" data-longitude="{place["longitude"]}"' in page.text


def test_nearby_without_active_stops_shows_guide_outage(client):
    page = client.get("/nearby")
    assert page.status_code == 503
    assert "temporarily unavailable" in page.text
