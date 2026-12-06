# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Application factory for the Student Support Case Management System.

The factory pattern lets tests build a fresh app with its own temporary
databases and settings, and keeps start-up steps in one readable place.
"""

import logging
from datetime import timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, logout_user
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from . import constants, db
from .config import get_config_class
from .extensions import (CONTENT_SECURITY_POLICY, PERMISSIONS_POLICY, csrf,
                         limiter, login_manager)
from .security import crypto
from .utils import format_date, format_datetime, parse_iso, to_iso, utc_now


def create_app(config_name=None, overrides=None):
    config_class = get_config_class(config_name)
    app = Flask(__name__)
    app.config.from_object(config_class)
    if overrides:
        app.config.update(overrides)

    # Refuse to run with missing or weak secrets (secure defaults).
    config_class.validate(app.config)

    # Behind a reverse proxy (nginx, IIS, Caddy) the proxy terminates HTTPS.
    # ProxyFix trusts exactly one proxy hop so that request.remote_addr and
    # the https scheme are correct for rate limiting, audit and cookies.
    if app.config.get("BEHIND_PROXY"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _configure_logging(app)
    db.init_app(app)
    db.init_schema(app)
    crypto.init_app(app)
    _init_extensions(app)
    _register_blueprints(app)
    _register_hooks(app)
    _register_error_handlers(app)
    _register_template_helpers(app)

    from .cli import register_commands
    register_commands(app)
    return app


def _configure_logging(app):
    """Technical errors go to a rotating log file (never to the user).

    The log is for operators. We never write passwords, case text or
    encryption keys into it; security events go to the audit database.
    """
    app.logger.setLevel(logging.INFO)
    if app.testing:
        return
    log_dir = Path(app.config["LOG_DIR"])
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    handler.setLevel(logging.INFO)
    app.logger.addHandler(handler)


def _init_extensions(app):
    from .models.users import load_user_from_session

    login_manager.init_app(app)
    login_manager.user_loader(load_user_from_session)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "info"
    # "strong" deletes the session if it is used from a different browser
    # or address, which makes a stolen cookie much less useful.
    login_manager.session_protection = "strong"

    csrf.init_app(app)
    limiter.init_app(app)

    https = app.config["FORCE_HTTPS"]
    app.extensions["talisman"] = Talisman(
        app,
        force_https=https,
        strict_transport_security=https,
        strict_transport_security_max_age=31536000,
        session_cookie_secure=app.config["SESSION_COOKIE_SECURE"],
        session_cookie_http_only=True,
        content_security_policy=CONTENT_SECURITY_POLICY,
        frame_options="DENY",
        referrer_policy="strict-origin-when-cross-origin",
        permissions_policy=PERMISSIONS_POLICY,
    )


def _register_blueprints(app):
    from .admin import bp as admin_bp
    from .auth import bp as auth_bp
    from .casework import bp as casework_bp
    from .main import bp as main_bp
    from .staff import bp as staff_bp
    from .student import bp as student_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(casework_bp)
    app.register_blueprint(admin_bp)


def _register_hooks(app):
    # Pages that must stay reachable while a password change is required.
    password_change_allowed = {"main.change_password", "auth.logout", "static"}

    @app.before_request
    def enforce_session_rules():
        """Idle timeout, absolute timeout and forced password change.

        Flask-Login has already rejected sessions of deactivated users and
        sessions with an old session_version (see models/users.py).
        """
        if request.endpoint == "static" or not current_user.is_authenticated:
            return None

        now = utc_now()
        last_active = parse_iso(session.get("last_active"))
        login_at = parse_iso(session.get("login_at"))
        idle_limit = timedelta(minutes=app.config["SESSION_IDLE_TIMEOUT_MINUTES"])
        absolute_limit = timedelta(hours=app.config["SESSION_ABSOLUTE_TIMEOUT_HOURS"])

        if (last_active is None or login_at is None
                or now - last_active > idle_limit or now - login_at > absolute_limit):
            from .audit import record_event
            record_event(constants.AUDIT_SESSION_EXPIRED)
            logout_user()
            session.clear()
            flash("Your session has ended because it was inactive. Please log in again.", "info")
            return redirect(url_for("auth.login"))

        session["last_active"] = to_iso(now)

        if current_user.must_change_password and request.endpoint not in password_change_allowed:
            flash("Please choose a new password before you continue.", "info")
            return redirect(url_for("main.change_password"))
        return None

    @app.after_request
    def prevent_caching_of_private_pages(response):
        # Case pages contain sensitive data. "no-store" stops the browser
        # from keeping a copy, so the Back button on a shared PC after logout
        # cannot show a previous student's case.
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        return response


def _register_error_handlers(app):
    """Friendly error pages that never show stack traces (fail securely)."""

    messages = {
        400: ("Bad request", "The request could not be understood. Please go back and try again."),
        403: ("Access denied", "You do not have permission to view this page. This attempt has been recorded."),
        404: ("Page not found", "The page or record you asked for does not exist, or you do not have access to it."),
        405: ("Method not allowed", "This action is not allowed for this page."),
        413: ("Request too large", "The information you sent is too large. Please shorten it and try again."),
        429: ("Too many requests", "Too many attempts were made in a short time. Please wait a minute and try again."),
        500: ("Something went wrong", "An unexpected error happened. The problem has been logged. Please try again later."),
    }

    def render_error(code):
        title, message = messages[code]
        return render_template("errors/error.html", code=code, title=title, message=message), code

    for code in messages:
        app.register_error_handler(code, lambda _e, code=code: render_error(code))

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        return render_template(
            "errors/error.html", code=400, title="Form expired",
            message="This form has expired or was not sent from this site. Please go back, refresh the page and try again.",
        ), 400


def _register_template_helpers(app):
    tz_name = app.config["DISPLAY_TIMEZONE"]
    app.add_template_filter(lambda v: format_datetime(v, tz_name), "datetime")
    app.add_template_filter(lambda v: format_date(v, tz_name), "date")

    # Fixed values as Jinja globals, so imported macros can use them too.
    app.jinja_env.globals.update(
        ROLE_LABELS=constants.ROLE_LABELS,
        STATUSES=constants.STATUSES,
        CATEGORIES=constants.CATEGORIES,
        SPECIAL_CATEGORIES=constants.SPECIAL_CATEGORY_CATEGORIES,
        IDLE_MINUTES=app.config["SESSION_IDLE_TIMEOUT_MINUTES"],
    )
