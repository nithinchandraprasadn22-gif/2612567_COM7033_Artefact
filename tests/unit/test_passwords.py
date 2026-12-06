# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for password hashing and the password policy (UT-01, UT-02)."""

import pytest

from app.security.passwords import (check_password_policy, dummy_verify, hash_password,
                                    verify_password)


def test_ut01_hash_is_salted_bcrypt_and_verifies(app):
    """UT-01: bcrypt hash, unique salt per hash, correct and wrong passwords."""
    with app.app_context():
        first = hash_password("river-lantern-orbit-42")
        second = hash_password("river-lantern-orbit-42")
    assert first.startswith("$2b$")
    assert first != second, "a new random salt must be used every time"
    assert "river-lantern-orbit-42" not in first
    assert verify_password("river-lantern-orbit-42", first)
    assert not verify_password("river-lantern-orbit-43", first)


@pytest.mark.parametrize("password, stored", [
    ("anything", "not-a-bcrypt-hash"),
    ("", "$2b$04$abcdefghijklmnopqrstuu"),
    (None, None),
    ("x" * 80, "$2b$04$abcdefghijklmnopqrstuu"),  # longer than bcrypt's 72 byte limit
])
def test_ut01_verify_never_raises_on_bad_input(password, stored):
    """UT-01: malformed input is treated as a failed match, not a crash."""
    assert verify_password(password, stored) is False


def test_ut01_dummy_verify_always_false(app):
    """UT-01: the timing-equaliser for unknown emails never authenticates."""
    with app.app_context():
        assert dummy_verify("whatever-password") is False


def test_ut01_cost_factor_comes_from_config(app):
    with app.app_context():
        assert hash_password("river-lantern-orbit-42").startswith("$2b$04$")  # testing config
    assert hash_password("river-lantern-orbit-42", rounds=5).startswith("$2b$05$")


@pytest.mark.parametrize("password, expected_fragment", [
    ("short", "at least 12"),
    ("a" * 65, "no more than 64"),
    ("password1234", "too common"),
    ("123456789012", "too common"),
    ("aaaaaaaaaaaaaa", "too common"),
    ("abcdefghijklm", "too common"),
    ("Password2026!", "common word"),
    ("!!Welcome!!2026", "common word"),
])
def test_ut02_policy_rejects_weak_passwords(password, expected_fragment):
    """UT-02: length limits, block list, trivial patterns and decorated common words."""
    problems = check_password_policy(password)
    assert problems, f"{password!r} should be rejected"
    assert expected_fragment in " ".join(problems)


def test_ut02_policy_rejects_personal_details():
    """UT-02: context-specific words (NIST SP 800-63B): email, name, Student ID."""
    assert check_password_policy("ashaverma-river-7", email="asha.verma@student.example.ac.uk")
    assert check_password_policy("Nithin-mountain-77", full_name="Nithin Chandra")
    assert check_password_policy("my-2100001-number", student_number="2100001")


def test_ut02_policy_accepts_a_long_passphrase():
    """UT-02: a passphrase that meets the policy has no problems."""
    assert check_password_policy("copper-meadow-violin-77", email="asha@student.example.ac.uk",
                                 full_name="Asha Verma", student_number="2100001") == []


def test_ut02_policy_handles_missing_password():
    assert check_password_policy(None) == ["Enter a password."]
