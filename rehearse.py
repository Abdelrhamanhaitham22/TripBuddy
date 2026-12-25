"""Run the public hackathon demo without signing in or spending AI quota."""

import json
import re
from http.cookiejar import CookieJar
from urllib.parse import urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener

LIVE = "https://abdelrahman22.pythonanywhere.com/"
ROUTES = [
    (["Gayer-Anderson Museum", "Cairo Citadel", "Museum of Islamic Art"], 303, 1190),
    (["Roda Island Nilometer", "The Hanging Church", "Coptic Museum",
      "National Museum of Egyptian Civilization"], 307, 1150),
]


def check(condition, description):
    if not condition:
        raise SystemExit(f"Rehearsal failed at {description}")
    print(f"Passed - {description}")


def fetch(browser, path, payload=None, token=None):
    request = Request(urljoin(LIVE, path))
    if payload is not None:
        request.data = json.dumps(payload).encode()
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("X-CSRFToken", token)
        request.add_header("Referer", urljoin(LIVE, "assistant"))
    with browser.open(request, timeout=25) as response:
        if response.headers.get_content_type() == "application/json":
            return json.load(response)
        return response.read().decode()


def routes(browser):
    for index, (names, minutes, cost) in enumerate(ROUTES):
        plan = fetch(browser, "api/plan", dict(
            budget=1500, available_hours=6, interests=["history", "culture"],
            include_hidden_gems=True, extra_expenses=200, variation=index,
        ))
        check([stop["name"] for stop in plan["itinerary"]] == names
              and plan["total_minutes"] == minutes and plan["expenses"]["total"] == cost,
              f"route {index + 1}, {minutes} minutes, {cost} EGP")


def main():
    browser = build_opener(HTTPCookieProcessor(CookieJar()))
    check(fetch(browser, "health") == {"status": "ok"}, "health")
    home = fetch(browser, "/")
    check('href="/plan"' in home and 'href="/plan?example=cairo"' in home, "homepage links")
    check('id="planner"' in fetch(browser, "plan"), "planner form")
    routes(browser)
    check("152 places" in fetch(browser, "guide"), "Cairo directory")
    check("Use my location" in fetch(browser, "nearby"), "nearby controls")
    check("All posts" in fetch(browser, "community"), "public community")
    page = fetch(browser, "assistant")
    token = re.search('data-token="([^"]+)"', page)
    check(token and "phrasebook" in page, "phrasebook and assistant form")
    reply = fetch(browser, "api/assistant", {"question": "Free attractions"}, token[1])
    check(reply["mode"] == "guide" and reply["places"], "guide answers without AI")
    check("qr.png" in fetch(browser, "demo"), "demo and QR link")


if __name__ == "__main__":
    main()
