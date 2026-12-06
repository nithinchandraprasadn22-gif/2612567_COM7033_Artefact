# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for safe redirects (UT-12) and configuration checks (UT-13)."""

import unittest

import pytest
from cryptography.fernet import Fernet

from app.config import (BaseConfig, ConfigError, DevelopmentConfig, ProductionConfig,
                        TestingConfig, get_config_class)
from app.security.redirects import is_safe_redirect


class TestSafeRedirect(unittest.TestCase):
    """UT-12: only local relative paths are accepted for ?next=."""

    def test_local_paths_allowed(self):
        for target in ("/student/", "/admin/cases?status=New", "/dashboard"):
            self.assertTrue(is_safe_redirect(target), target)

    def test_external_and_tricky_targets_blocked(self):
        for target in ("https://evil.example/login", "//evil.example", "/\\evil.example",
                       "javascript:alert(1)", "http:/evil.example", "evil.example",
                       "/ok\nSet-Cookie: x=1", "", None, 42):
            self.assertFalse(is_safe_redirect(target), repr(target))


def good_settings(**changes):
    settings = {
        "SECRET_KEY": "s" * 40,
        "AUDIT_HMAC_KEY": "h" * 40,
        "FIELD_ENCRYPTION_KEYS": Fernet.generate_key().decode(),
    }
    settings.update(changes)
    return settings


def test_ut13_valid_settings_pass():
    """UT-13: strong secrets are accepted."""
    BaseConfig.validate(good_settings())


@pytest.mark.parametrize("changes, message", [
    ({"SECRET_KEY": None}, "SECRET_KEY"),
    ({"SECRET_KEY": "short"}, "SECRET_KEY"),
    ({"AUDIT_HMAC_KEY": ""}, "AUDIT_HMAC_KEY"),
    ({"FIELD_ENCRYPTION_KEYS": ""}, "at least one Fernet key"),
    ({"FIELD_ENCRYPTION_KEYS": "not-a-key"}, "not a valid Fernet key"),
])
def test_ut13_unsafe_settings_stop_start_up(changes, message):
    """UT-13: the app refuses to start with missing or weak secrets."""
    with pytest.raises(ConfigError, match=message):
        BaseConfig.validate(good_settings(**changes))


def test_ut13_production_is_the_default_and_secure(monkeypatch):
    monkeypatch.delenv("FLASK_CONFIG", raising=False)
    assert get_config_class() is ProductionConfig
    assert ProductionConfig.SESSION_COOKIE_SECURE and ProductionConfig.FORCE_HTTPS
    assert ProductionConfig.DEBUG is False
    assert DevelopmentConfig.DEBUG is False
    assert get_config_class("Testing") is TestingConfig
    with pytest.raises(ConfigError):
        get_config_class("staging")
