import pytest

from account_forms import LOGIN, post

FIELDS = dict(
    display_name="Nour", bio="مرحبا <b>!", avatar="🌴 Palm", budget="0",
    interests=["nature"], language="Arabic", currency="EUR", transport="Taxi",
)
PUBLIC = "/travelers/cairo_1"


def test_preferences_survive_new_login_and_fill_planner(signed_in):
    assert post(signed_in, "/profile", **FIELDS).status_code == 303
    post(signed_in, "/logout")
    assert 'value="1500"' in signed_in.get("/plan").text
    post(signed_in, "/login", **LOGIN)
    example = signed_in.get("/plan?example=cairo")
    assert 'value="1500"' in example.text and 'value="history" checked' in example.text
    home = signed_in.get("/plan")
    assert home.cache_control.no_store
    assert "selected>Taxi</option>" in home.text
    assert home.text.count("selected>EUR</option>") == 2
    assert 'name="budget" min="0" required value="0"' in home.text
    assert 'value="nature" checked' in home.text
    assert 'value="history" checked' not in home.text
    profile = signed_in.get("/profile").text
    for key in ("language", "avatar", "transport", "currency"):
        assert f'selected>{FIELDS[key]}</option>' in profile


def test_visitor_only_sees_explicitly_published_identity(signed_in):
    visitor = signed_in.application.test_client()
    assert visitor.get("/profile").status_code == 302
    post(signed_in, "/profile", **FIELDS)
    assert visitor.get(PUBLIC).status_code == 404
    post(signed_in, "/profile", **FIELDS, published="on")
    page = visitor.get(PUBLIC)
    assert page.status_code == 200 and page.cache_control.no_store
    assert "Nour" in page.text and "مرحبا &lt;b&gt;" in page.text and "🌴 Palm" in page.text
    for private in ("Taxi", "Arabic", "EUR", "nature", "budget"):
        assert private not in page.text
    post(signed_in, "/profile", **FIELDS)
    assert visitor.get(PUBLIC).status_code == 404


@pytest.mark.parametrize("invalid", [
    {"budget": "-1"}, {"budget": "1.2"}, {"budget": "1000000000"},
    {"display_name": "  "}, {"display_name": "x" * 51}, {"bio": "x" * 241},
    {"interests": []}, {"interests": ["nature", "fake"]}, {"avatar": "unknown"},
])
def test_invalid_profile_cannot_be_published(signed_in, invalid):
    response = post(signed_in, "/profile", **(FIELDS | invalid), published="on")
    assert response.status_code == 400
    assert signed_in.get(PUBLIC).status_code == 404
