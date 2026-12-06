# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Integration tests for failure handling (availability and fail-secure paths)."""

import logging
import sqlite3

import pytest

from app import audit as audit_module
from app.models import users as user_repo
from app.security.decorators import role_required
from tests.conftest import PASSWORD


def test_audit_write_failure_does_not_break_the_request_but_is_logged(app, people, login, monkeypatch, caplog):
    """If audit.db is unavailable, the user's action still completes and the
    event is written to the application log at CRITICAL level (design
    decision: availability, with evidence kept)."""
    class BrokenConnection:
        def execute(self, *args, **kwargs):
            raise sqlite3.OperationalError("database is locked")

        def rollback(self):
            pass

    monkeypatch.setattr(audit_module, "get_audit_db", lambda: BrokenConnection())
    with caplog.at_level(logging.CRITICAL):
        response = login(people.student).get("/student/")
    assert response.status_code == 200
    assert any("AUDIT WRITE FAILED action=login_success" in r.message for r in caplog.records)


def test_registration_race_on_unique_email_gives_friendly_message(app, client, monkeypatch, make_user):
    """Two sign-ups with the same email at the same moment: the database
    UNIQUE constraint wins and the user sees a normal message, not an error."""
    existing = make_user(email="race@student.example.ac.uk")
    monkeypatch.setattr(user_repo, "email_exists", lambda email: False)
    response = client.post("/auth/register", data={
        "full_name": "Race Condition", "email": existing.email, "student_number": "2188888",
        "course": "BSc Timing", "password": PASSWORD, "confirm_password": PASSWORD, "accept_privacy": "y"})
    assert response.status_code == 200
    assert b"could not be created" in response.data


def test_role_required_rejects_unknown_roles_at_start_up():
    """A typo such as @role_required('admn') fails when the app loads, not silently at run time."""
    with pytest.raises(ValueError):
        role_required("admn")


def test_password_hashing_works_outside_an_app_context():
    """Scripts that hash outside Flask fall back to the production cost factor."""
    from app.security.passwords import hash_password
    assert hash_password("granite-willow-saffron-64").startswith("$2b$12$")
