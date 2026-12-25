import re
from pathlib import Path

from flask import Blueprint, current_app, render_template, request, url_for

from database.limits import reserve_attempt
from services.assistant import conversation, generate, matches

assistant = Blueprint("assistant", __name__)


def credentials():
    path = current_app.config["WORKERS_FREE_FILE"]
    try:
        account, token = path.read_text(encoding="ascii").splitlines()
    except (OSError, ValueError):
        return None
    if re.fullmatch("[a-f0-9]{32}", account) and re.fullmatch(r"\S{20,256}", token):
        return account, token
    return None


@assistant.record_once
def configure_workers(state):
    state.app.config.setdefault("WORKERS_FREE_FILE", Path.home() / ".tripbuddy-workers-free")


def guide_answer(question, places):
    if re.search(r"[\u0600-\u06ff]", question):
        return "اقتراحات من دليل القاهرة" if places else "جرّب البحث عن مقاهي أو فنادق أو أماكن مجانية في القاهرة."
    if places:
        return "Here are some matches from the Cairo guide."
    return "Try a Cairo place name, cafés, hotels, hidden gems or free attractions."


def answer(messages, places):
    fallback = guide_answer(messages[-1]["content"], places)
    access = credentials()
    if not access or request.json.get("ai") is not True:
        return "guide", fallback
    buckets = [(f"chat:address:{request.remote_addr}", 8), ("chat:all", 40)]
    if not reserve_attempt(current_app.config["DATABASE"], buckets):
        return "limited", fallback
    reply = generate(access, messages, places)
    return ("ai", reply) if reply else ("unavailable", fallback)


@assistant.get("/assistant")
def page():
    return render_template("assistant.html", connected=bool(credentials()))


@assistant.post("/api/assistant")
def chat():
    try:
        messages = conversation(request.get_json(silent=True))
    except (ValueError, RecursionError):
        return {"error": "Enter a question up to 800 characters and at most two previous exchanges."}, 400
    places = matches(messages[-1]["content"])
    mode, reply = answer(messages, places)
    links = [
        {"name": p["name"], "area": p["area"], "url": url_for("place", key=p["id"])}
        for p in places
    ]
    return {"mode": mode, "reply": reply, "places": links}
