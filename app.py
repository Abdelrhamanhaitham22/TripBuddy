import mimetypes
from hashlib import sha256
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for
from flask_login import current_user

from api import api
from assistant import assistant, credentials
from auth import configure_auth
from catalog import catalog
from community import community
from config import Development, Production
from database import community as posts, library
from database.guide import GuideUnavailable, cairo_directory, guide_entries
from library import saved
from services import explore
from profiles import planner_defaults, profiles


def asset_version(path):
    # A corrected MIME type must also invalidate a previously cached response.
    content_type, _ = mimetypes.guess_type(path)
    return sha256(f"{content_type}\0".encode() + path.read_bytes()).hexdigest()[:16]


def asset_versions(app):
    if app.config["SEND_FILE_MAX_AGE_DEFAULT"] == 0:
        return {}
    root = Path(app.static_folder)
    return {
        path.relative_to(root).as_posix(): asset_version(path)
        for path in root.rglob("*") if path.suffix in {".css", ".js", ".svg"} and path.is_file()
    }


def configure_assets(app):
    mimetypes.add_type("text/javascript", ".js")
    versions = asset_versions(app)

    @app.template_global()
    def asset_url(filename):
        return url_for("static", filename=filename, v=versions.get(filename))

    @app.after_request
    def cache_versioned_assets(response):
        if request.endpoint == "static" and response.status_code in (200, 304):
            filename = request.view_args["filename"]
            if filename in versions and request.args.get("v") == versions[filename]:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if response.mimetype == "text/html":
        private = request.blueprint in {"auth", "profiles", "saved", "assistant", "community"} or (
            request.endpoint in {"home", "planner", "guide", "nearby", "place"} and current_user.is_authenticated
        )
        response.headers["Cache-Control"] = "no-store" if private else "no-cache"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
            "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
    elif request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    return response


def create_app(config=Production):
    app = Flask(__name__)
    app.config.from_object(config)
    app.register_blueprint(api)
    app.register_blueprint(assistant)
    app.register_blueprint(catalog)
    app.register_blueprint(profiles)
    app.register_blueprint(saved)
    app.register_blueprint(community)
    configure_auth(app)
    app.after_request(response_headers)
    configure_assets(app)

    @app.get("/")
    def home():
        return render_template("home.html")

    @app.get("/plan")
    def planner():
        try:
            landmarks = guide_entries()
        except GuideUnavailable:
            # Keep the planner and currency converter accessible during guide outages.
            landmarks = []
        example = request.args.get("example") == "cairo"
        return render_template("index.html", example=example, landmarks=landmarks, services=explore.SECTIONS,
                               connected=bool(credentials()), **planner_defaults(example))

    @app.get("/guide")
    def guide():
        filters = explore.filter_options(request.args)
        return render_template("guide.html", **explore.search(explore.directory(), filters))

    @app.get("/nearby")
    def nearby():
        return render_template("nearby.html", **explore.search(explore.directory(), {}))

    @app.get("/places/<path:key>")
    def place(key):
        data = explore.directory()
        item = explore.find_place(data, key)
        favorite = current_user.is_authenticated and item["id"] in library.favorite_ids(
            app.config["DATABASE"], current_user.user_id
        )
        return render_template(
            "place.html", place=item, data=data, favorite=favorite,
            filters=explore.filter_options(request.args), ratings=posts.ratings(app.config["DATABASE"], key),
        )

    @app.get("/demo")
    def demo():
        return redirect(url_for("static", filename="demo/index.html"))

    @app.get("/health")
    def health():
        cairo_directory()
        return {"status": "ok"}

    @app.errorhandler(GuideUnavailable)
    def unavailable_guide(error):
        app.logger.error("Guide unavailable: %s", error, exc_info=True)
        if request.blueprint == "community" or request.endpoint in {"guide", "nearby", "place"}:
            return render_template("guide.html", unavailable=True), 503
        return {"error": "The Cairo guide is temporarily unavailable. Please try again shortly."}, 503

    return app


app = create_app()

if __name__ == "__main__":
    create_app(Development).run(host="127.0.0.1", port=5000, use_reloader=True)
