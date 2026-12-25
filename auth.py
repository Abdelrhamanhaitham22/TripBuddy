import re

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFError, CSRFProtect

from api import conversion, plan
from database import accounts
from database.limits import reserve_attempt

auth = Blueprint("auth", __name__)


def database():
    return current_app.config["DATABASE"]


def configure_auth(app):
    app.before_request(limit_account_requests)
    login = LoginManager(app)
    login.login_view = "auth.login"
    login.login_message = None
    login.user_loader(lambda session_id: accounts.lookup(database(), session_id))
    csrf = CSRFProtect(app)
    # Both public calculations are stateless and accept JSON without a user session.
    csrf.exempt(plan)
    csrf.exempt(conversion)
    app.register_blueprint(auth)


def limit_account_requests():
    if request.blueprint in {"assistant", "community"}:
        request.max_content_length = 32768
    elif request.blueprint in {"auth", "profiles", "saved"}:
        request.max_content_length = 8192


def page(title, **context):
    return render_template("account.html", title=title, **context)


@auth.errorhandler(CSRFError)
def expired_form(error):
    return page("Form expired", retry=True, error="Open a fresh form and try again."), 400


@auth.before_request
def protect_account_forms():
    if request.endpoint in {"auth.register", "auth.login", "auth.recover"}:
        if current_user.is_authenticated:
            return redirect(url_for("auth.settings"))
    if request.method != "POST" or request.endpoint == "auth.logout":
        return None
    buckets = [(f"address:{request.remote_addr}", 60)]
    if request.endpoint in {"auth.login", "auth.recover"}:
        username = request.form.get("username", "").strip().lower()
        buckets.append((f"{request.endpoint}:{username}", 8))
    if not reserve_attempt(database(), buckets):
        return page("Please wait", retry=True, error="Too many attempts. Try again in 15 minutes."), 429
    return None


def new_password():
    password = request.form.get("password", "")
    if password != request.form.get("confirm", ""):
        raise ValueError("The passwords do not match.")
    return password


def issue_code(code):
    return page("Save your recovery code", code=code)


@auth.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return page("Create account")
    username = request.form.get("username", "").strip()
    try:
        code = accounts.register(database(), username, new_password())
    except ValueError as error:
        return page("Create account", error=str(error)), 400
    return issue_code(code)


@auth.route("/recover-account", methods=["GET", "POST"])
def recover():
    if request.method == "GET":
        return page("Recover account")
    username = request.form.get("username", "").strip()
    recovery = request.form.get("code", "").strip()
    try:
        code = accounts.reset_password(database(), username, recovery, new_password())
    except ValueError as error:
        return page("Recover account", error=str(error)), 400
    return issue_code(code)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return page("Sign in")
    username = request.form.get("username", "").strip()
    user = accounts.authenticate(database(), username, request.form.get("password", ""))
    if not user:
        return page("Sign in", error="Check your username and password."), 401
    session.clear()
    login_user(user, remember=request.form.get("remember") == "on")
    key = request.args.get("place", "")
    if re.fullmatch(r"(?:(?:node|way)/)?[1-9][0-9]{0,18}", key):
        return redirect(url_for("place", key=key), code=303)
    return redirect(url_for("home"), code=303)


def clear_login():
    session.clear()
    logout_user()


@auth.post("/logout")
@login_required
def logout():
    accounts.sign_out(database(), current_user.id)
    clear_login()
    return redirect(url_for("home"), code=303)


@auth.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "GET":
        return page("Account settings")
    password = request.form.get("current_password", "")
    if accounts.authenticate(database(), current_user.username, password) != current_user:
        return page("Account settings", error="Check your current password."), 403
    if request.form.get("action") == "delete":
        return delete_account()
    try:
        code = accounts.change_password(database(), current_user.id, new_password())
    except ValueError as error:
        return page("Account settings", error=str(error)), 400
    clear_login()
    return issue_code(code)


def delete_account():
    if request.form.get("confirm_delete") != current_user.username:
        return page("Account settings", error="Type your exact username to delete."), 400
    accounts.delete_account(database(), current_user.id)
    clear_login()
    return redirect(url_for("home"), code=303)
