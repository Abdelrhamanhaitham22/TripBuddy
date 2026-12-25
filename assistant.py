import re
from pathlib import Path

from flask import Blueprint, current_app, render_template, request, url_for

from api import preferences, service_category, with_services
from database.guide import guide_entries
from database.limits import reserve_attempt
from services import recommendations
from services.assistant import TOOLS, assistant_messages, checked_text, conversation, generate, matches
from services.planner import trip_plan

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


def inference(messages):
    access = credentials()
    if not access:
        return "offline", None
    buckets = [(f"chat:address:{request.remote_addr}", 8), ("chat:all", 40)]
    if not reserve_attempt(current_app.config["DATABASE"], buckets):
        return "limited", None
    reply = generate(access, messages)
    return ("ai", reply) if reply else ("unavailable", None)


def answer(messages, places, tool):
    fallback = (guide_answer(messages[-1]["content"], places) if tool == "ask"
                else "No AI reply. Try again later or switch to Ask for local Cairo searches.")
    if request.json.get("ai") is not True:
        return "guide", fallback
    mode, reply = inference(assistant_messages(tool, places, messages))
    if mode == "offline":
        mode = "guide" if tool == "ask" else "unavailable"
    return mode, reply or fallback


def recommended_plan(guide, settings, goal):
    first = trip_plan(guide, settings | {"variation": 0})
    count = first["starting_options"]
    if count < 2:
        return first | {"selection": "single", "variation": 0}
    limit = min(count, 3) if settings["origin"] else count
    routes = [first] + [trip_plan(guide, settings | {"variation": i}) for i in range(1, limit)]
    mode, reply = inference(recommendations.route_messages(routes, goal))
    if reply:
        try:
            index, reason = recommendations.selection(reply, limit)
        except ValueError:
            mode = "unavailable"
        else:
            return routes[index] | {"selection": mode, "variation": index, "reason": reason}
    return first | {"selection": mode, "variation": 0}


@assistant.post("/api/recommendations")
def recommend():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or payload.get("ai") is not True:
            return {"error": "Enable AI to compare routes."}, 400
        guide = guide_entries()
        settings = preferences(payload, guide)
        category = service_category(payload)
        goal = checked_text(payload.get("goal"), 300)
        return with_services(recommended_plan(guide, settings, goal), category)
    except (UnicodeError, RecursionError):
        return {"error": "Enter a short travel preference."}, 400
    except ValueError as error:
        return {"error": str(error)}, 400


@assistant.get("/assistant")
def page():
    return render_template("assistant.html", connected=bool(credentials()), tools=TOOLS)


@assistant.post("/api/assistant")
def chat():
    try:
        messages = conversation(request.get_json(silent=True))
    except (ValueError, RecursionError):
        return {"error": "Enter a question up to 800 characters and at most two previous exchanges."}, 400
    tool = request.json.get("tool", "ask")
    if not isinstance(tool, str) or (tool != "ask" and tool not in TOOLS):
        return {"error": "Choose a supported assistant tool."}, 400
    if tool != "ask" and request.json.get("ai") is not True:
        return {"error": "Enable AI to use this tool."}, 400
    places = matches(messages[-1]["content"]) if tool == "ask" else []
    mode, reply = answer(messages, places, tool)
    links = [
        {"name": p["name"], "area": p["area"], "url": url_for("place", key=p["id"])}
        for p in places
    ]
    return {"mode": mode, "reply": reply, "places": links}
