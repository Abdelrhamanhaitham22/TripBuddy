import json
import logging
import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from http.client import HTTPException
from threading import Lock
from time import time
from urllib.request import urlopen

CURRENCIES = ("EGP", "USD", "EUR", "GBP", "SAR", "AED")
FEED = "https://open.er-api.com/v6/latest/EGP"
HOUR = 3600
MAX_AGE = 72 * HOUR


class RatesUnavailable(Exception):
    pass


def fetch_rates(now):
    with urlopen(FEED, timeout=4) as response:
        data = json.loads(response.read(65536))
    if not isinstance(data, dict) or data.get("result") != "success" or data.get("base_code") != "EGP":
        raise ValueError("Expected a successful EGP feed")
    updated, due = data.get("time_last_update_unix"), data.get("time_next_update_unix")
    if type(updated) is not int or type(due) is not int or not updated < due <= updated + 48 * HOUR:
        raise ValueError("Invalid exchange rate dates")
    if not 0 <= now - updated < MAX_AGE:
        raise ValueError("Exchange rates outside the usable window")
    return updated, due, checked_rates(data.get("rates"))


def checked_rates(values):
    if not isinstance(values, dict) or values.get("EGP") != 1:
        raise ValueError("Missing base rate")
    rates = {}
    for code in CURRENCIES:
        value = values.get(code)
        if type(value) not in (int, float) or not 0.000001 <= value <= 10000:
            raise ValueError(f"Invalid {code} rate")
        rates[code] = Decimal(str(value))
    return rates


class RateCache:
    def __init__(self):
        self.lock = Lock()
        self.snapshot = None
        self.retry_at = 0

    def latest(self):
        with self.lock:
            now = time()
            if now >= self.retry_at:
                self.refresh(now)
            if not self.snapshot or now - self.snapshot[0] >= MAX_AGE:
                raise RatesUnavailable
            updated, due, rates = self.snapshot
            return rates, datetime.fromtimestamp(updated, timezone.utc).isoformat(), now >= due

    def refresh(self, now):
        # Back off even on a cold start so an outage cannot trigger a request per visitor.
        self.retry_at = now + HOUR
        try:
            snapshot = fetch_rates(now)
        except (OSError, HTTPException, ValueError, RecursionError) as error:
            logging.getLogger(__name__).warning("Currency refresh failed: %s", error)
            return
        if not self.snapshot or snapshot[0] >= self.snapshot[0]:
            self.snapshot = snapshot
            self.retry_at = max(self.retry_at, snapshot[1])


def amounts_from(payload):
    values = payload.get("amounts")
    if not isinstance(values, list) or not 1 <= len(values) <= 10:
        raise ValueError("Enter one to ten amounts.")
    if any(not isinstance(v, str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", v) for v in values):
        raise ValueError("Enter a nonnegative amount up to 999999999.99 with at most two decimal places.")
    return [Decimal(value) for value in values]


def convert(payload, cache):
    if not isinstance(payload, dict):
        raise ValueError("Send source, target and amounts.")
    source, target = payload.get("source"), payload.get("target")
    if source not in CURRENCIES or target not in CURRENCIES:
        raise ValueError("Choose supported currencies.")
    amounts = amounts_from(payload)
    if source == target:
        return {"amounts": [format(value, ".2f") for value in amounts], "updated": None, "stale": False}
    rates, updated, stale = cache.latest()
    converted = [
        str((value * rates[target] / rates[source]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        for value in amounts
    ]
    return {"amounts": converted, "updated": updated, "stale": stale}
