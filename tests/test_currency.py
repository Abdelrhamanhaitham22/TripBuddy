from io import BytesIO
import json
from unittest.mock import patch

import pytest

REQUEST = dict(source="USD", target="EUR", amounts=["0", "1.25", "10"])
FEED = dict(result="success", base_code="EGP", time_last_update_unix=100000,
            time_next_update_unix=186400,
            rates=dict(EGP=1, USD=0.02, EUR=0.018, GBP=0.015, SAR=0.075, AED=0.073))


def response(**changes):
    return BytesIO(json.dumps(FEED | changes).encode())


@pytest.fixture
def provider():
    with patch("services.currency.urlopen") as network, patch("services.currency.time", return_value=101000) as clock:
        yield network, clock


def test_cross_conversion_rounds_half_up_and_reuses_daily_rates(client, provider):
    network, clock = provider
    network.return_value = response()
    result = client.post("/api/convert", json=REQUEST)
    assert result.json == dict(amounts=["0.00", "1.13", "9.00"], updated="1970-01-02T03:46:40+00:00", stale=False)
    clock.return_value = 186399
    reverse = client.post("/api/convert", json=dict(REQUEST, target="EGP"))
    assert reverse.json["amounts"] == ["0.00", "62.50", "500.00"]
    network.assert_called_once_with("https://open.er-api.com/v6/latest/EGP", timeout=4)


def test_outage_marks_cached_estimates_then_stops_at_three_days(client, provider):
    network, clock = provider
    network.side_effect = [response(), TimeoutError(), TimeoutError()]
    assert client.post("/api/convert", json=REQUEST).status_code == 200
    clock.return_value = 186400
    cached = client.post("/api/convert", json=REQUEST)
    assert cached.json["stale"] and cached.json["amounts"][2] == "9.00"
    clock.return_value = 100000 + 72 * 3600
    assert client.post("/api/convert", json=REQUEST).status_code == 503


@pytest.mark.parametrize("bad", [dict(base_code="USD"), dict(rates=FEED["rates"] | {"USD": 0}),
                                 dict(time_last_update_unix=101001), dict(rates={})])
def test_invalid_feed_backs_off_then_recovers(client, provider, bad):
    network, clock = provider
    network.side_effect = [response(**bad), response()]
    for _ in range(2):
        assert client.post("/api/convert", json=REQUEST).status_code == 503
    clock.return_value += 3600
    assert client.post("/api/convert", json=REQUEST).json["amounts"][2] == "9.00"


@pytest.mark.parametrize("invalid", [dict(source=[]), dict(target="XYZ"), dict(amounts=[]),
    dict(amounts=["1"] * 11), dict(amounts=[True]), dict(amounts=["-1"]), dict(amounts=["0.001"]),
    dict(amounts=["NaN"]), dict(amounts=["1000000000"])])
def test_invalid_conversion_never_contacts_provider(client, provider, invalid):
    network, _ = provider
    assert client.post("/api/convert", json=REQUEST | invalid).status_code == 400
    network.assert_not_called()


def test_same_currency_needs_no_feed(client, provider):
    network, _ = provider
    result = client.post("/api/convert", json=dict(REQUEST, source="EUR", amounts=["999999999.99"]))
    assert result.json["amounts"] == ["999999999.99"] and result.json["updated"] is None
    network.assert_not_called()
