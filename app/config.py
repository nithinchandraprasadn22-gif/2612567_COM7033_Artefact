# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Configuration classes for each environment.

Secrets (the session key, encryption keys and the audit HMAC key) are read
from environment variables. In development they come from a local `.env`
file that is listed in .gitignore, so they never reach the Git repository.
The module taught `.env + python-dotenv` for secrets management and this
file follows the same idea.

Secure defaults: the production settings are the default choice, debug mode
is always off unless a developer turns it on on purpose, and the app refuses
to start if a secret is missing or too weak.
"""

import os
import secrets
from datetime import timedelta
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Project root folder (one level above the "app" package).
BASE_DIR = Path(__file__).resolve().parent.parent

# Load the .env file if it exists. Real environment variables win over the
# file, which is what we want on a production server.
load_dotenv(BASE_DIR / ".env")


def _env_bool(name, default=False):
    """Read a true/false setting from the environment in a forgiving way."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _data_dir():
    return Path(os.environ.get("SSCMS_DATA_DIR", BASE_DIR / "instance"))


class ConfigError(RuntimeError):
    """Raised when the app is started with unsafe or missing settings."""


class BaseConfig:
    """Settings shared by every environment."""

    # --- Secrets (never hard coded) ----------------------------------------
    SECRET_KEY = os.environ.get("SECRET_KEY")
    # Comma separated list. The FIRST key encrypts new data, all keys can
    # decrypt. This allows key rotation without losing old records.
    FIELD_ENCRYPTION_KEYS = os.environ.get("FIELD_ENCRYPTION_KEYS", "")
    # Separate key for the audit hash chain, so that someone who can edit
    # audit.db still cannot produce valid hashes.
    AUDIT_HMAC_KEY = os.environ.get("AUDIT_HMAC_KEY")

    # --- Three separate databases (data segregation) ------------------------
    DATA_DIR = _data_dir()
    IDENTITY_DB_PATH = os.environ.get("IDENTITY_DB_PATH", str(DATA_DIR / "identity.db"))
    CASES_DB_PATH = os.environ.get("CASES_DB_PATH", str(DATA_DIR / "cases.db"))
    AUDIT_DB_PATH = os.environ.get("AUDIT_DB_PATH", str(DATA_DIR / "audit.db"))

    # --- Logging -------------------------------------------------------------
    LOG_DIR = os.environ.get("LOG_DIR", str(BASE_DIR / "logs"))

    # --- Session security ----------------------------------------------------
    SESSION_COOKIE_NAME = "sscms_session"
    SESSION_COOKIE_HTTPONLY = True        # JavaScript cannot read the cookie (XSS)
    SESSION_COOKIE_SAMESITE = "Lax"       # cookie not sent on cross-site POST (CSRF)
    SESSION_COOKIE_SECURE = True          # only sent over HTTPS
    SESSION_IDLE_TIMEOUT_MINUTES = 15     # shared office PCs: log out when idle
    SESSION_ABSOLUTE_TIMEOUT_HOURS = 8    # even an active session ends after a work day
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=SESSION_IDLE_TIMEOUT_MINUTES)
    SESSION_REFRESH_EACH_REQUEST = True
    # We never issue a "remember me" cookie, but if Flask-Login ever did,
    # these settings keep it safe as well.
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # --- Request limits (denial of service) ---------------------------------
    MAX_CONTENT_LENGTH = 64 * 1024        # 64 KB is far more than any form needs

    # --- CSRF ----------------------------------------------------------------
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600            # token valid for one hour

    # --- Rate limiting (Flask-Limiter) ---------------------------------------
    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = "300 per minute"
    RATELIMIT_HEADERS_ENABLED = True
    LOGIN_RATE_LIMIT = "10 per minute"
    REGISTER_RATE_LIMIT = "5 per minute;30 per hour"

    # --- Password hashing and lockout ----------------------------------------
    BCRYPT_ROUNDS = 12                    # about 0.56 s per hash measured on the dev VM (OWASP: under 1 s)
    LOCKOUT_THRESHOLD = 5                 # module UC-01: 5 failed attempts
    LOCKOUT_MINUTES = 15                  # module UC-01: lock for 15 minutes

    # --- HTTPS and proxy -----------------------------------------------------
    FORCE_HTTPS = True
    BEHIND_PROXY = _env_bool("BEHIND_PROXY", False)

    # --- Business settings -------------------------------------------------
    # Optional: only allow student emails from the university domain.
    STUDENT_EMAIL_DOMAIN = os.environ.get("STUDENT_EMAIL_DOMAIN", "").strip().lower()
    RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", 6 * 365))
    CASES_PER_PAGE = 20
    AUDIT_PER_PAGE = 50
    DISPLAY_TIMEZONE = "Europe/London"

    DEBUG = False
    TESTING = False

    @classmethod
    def validate(cls, settings):
        """Stop the app from starting with missing or weak secrets.

        `settings` is the final config dictionary of the app (after any
        overrides), so the checks see exactly what the app will use.
        """
        problems = []
        secret = settings.get("SECRET_KEY") or ""
        if len(secret) < 32:
            problems.append("SECRET_KEY must be set and at least 32 characters long.")
        hmac_key = settings.get("AUDIT_HMAC_KEY") or ""
        if len(hmac_key) < 32:
            problems.append("AUDIT_HMAC_KEY must be set and at least 32 characters long.")
        keys = [k.strip() for k in (settings.get("FIELD_ENCRYPTION_KEYS") or "").split(",") if k.strip()]
        if not keys:
            problems.append("FIELD_ENCRYPTION_KEYS must contain at least one Fernet key.")
        for key in keys:
            try:
                Fernet(key.encode())
            except (ValueError, TypeError):
                problems.append("FIELD_ENCRYPTION_KEYS contains a key that is not a valid Fernet key.")
                break
        if problems:
            raise ConfigError(
                "Unsafe configuration: " + " ".join(problems)
                + " Run 'python scripts/generate_keys.py' to create a local .env file."
            )


class ProductionConfig(BaseConfig):
    """Used on the real server behind an HTTPS reverse proxy."""

    ENV_NAME = "production"


class DevelopmentConfig(BaseConfig):
    """Used on a developer machine over plain http://127.0.0.1."""

    ENV_NAME = "development"
    SESSION_COOKIE_SECURE = False     # local http, no TLS on a laptop
    REMEMBER_COOKIE_SECURE = False
    FORCE_HTTPS = False


class TestingConfig(BaseConfig):
    """Used by pytest. Fresh random secrets are made for every test run."""

    ENV_NAME = "testing"
    TESTING = True
    SECRET_KEY = secrets.token_urlsafe(48)
    AUDIT_HMAC_KEY = secrets.token_urlsafe(48)
    FIELD_ENCRYPTION_KEYS = Fernet.generate_key().decode()
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    FORCE_HTTPS = False
    WTF_CSRF_ENABLED = False          # switched back on in the CSRF security test
    RATELIMIT_ENABLED = False         # switched back on in the rate limit test
    BCRYPT_ROUNDS = 4                 # fast hashing so the test suite runs quickly


CONFIG_BY_NAME = {
    "production": ProductionConfig,
    "development": DevelopmentConfig,
    "testing": TestingConfig,
}


def get_config_class(name=None):
    """Pick the config class. Production is the safe default."""
    name = (name or os.environ.get("FLASK_CONFIG") or "production").strip().lower()
    if name not in CONFIG_BY_NAME:
        raise ConfigError(f"Unknown FLASK_CONFIG value: {name!r}")
    return CONFIG_BY_NAME[name]
