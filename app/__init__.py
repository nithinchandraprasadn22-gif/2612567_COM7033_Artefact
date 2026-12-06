"""Application factory for the Student Support Case Management System.

The factory pattern lets tests build a fresh app with its own temporary
databases and settings, and keeps start-up steps in one readable place.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db
from .config import get_config_class
from .extensions import (CONTENT_SECURITY_POLICY, PERMISSIONS_POLICY, csrf,
                         limiter, login_manager, talisman)
from .security import crypto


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
    talisman.init_app(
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
