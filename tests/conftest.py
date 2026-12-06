# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Shared pytest fixtures.

Every test gets a brand new app with its own three temporary database files
(tmp_path), so tests never share data and never touch the real databases.
Test users and cases are synthetic.
"""

import itertools
import re
from types import SimpleNamespace

import pytest

from app import create_app
from app.constants import ROLE_ADMIN, ROLE_STAFF, ROLE_STUDENT
from app.models import cases as case_repo
from app.models import users as user_repo
from app.security.passwords import hash_password

PASSWORD = "copper-meadow-violin-77"


def build_app(tmp_path, config_name="testing", **overrides):
    settings = {
        "IDENTITY_DB_PATH": str(tmp_path / "identity.db"),
        "CASES_DB_PATH": str(tmp_path / "cases.db"),
        "AUDIT_DB_PATH": str(tmp_path / "audit.db"),
        "LOG_DIR": str(tmp_path / "logs"),
    }
    settings.update(overrides)
    return create_app(config_name, settings)


@pytest.fixture
def app(tmp_path):
    return build_app(tmp_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    """Create a user directly in identity.db and return a simple record."""
    counter = itertools.count(1)

    def _make(role=ROLE_STUDENT, email=None, name=None, password=PASSWORD, must_change=False):
        n = next(counter)
        email = email or f"{role}{n}@example.ac.uk"
        name = name or f"Test {role.title()} {chr(64 + n)}"
        number = f"21{n:05d}" if role == ROLE_STUDENT else None
        course = "BSc Testing" if role == ROLE_STUDENT else None
        with app.app_context():
            user_id = user_repo.create_user(email, name, role, hash_password(password), number, course,
                                            must_change_password=must_change, privacy_accepted=True)
        return SimpleNamespace(id=user_id, email=email, name=name, password=password, role=role,
                               student_number=number)

    return _make


@pytest.fixture
def login(app):
    """Return a new logged-in test client for the given user."""

    def _login(user, password=None):
        c = app.test_client()
        response = c.post("/auth/login", data={"email": user.email, "password": password or user.password})
        assert response.status_code == 302, "login should redirect on success"
        return c

    return _login


@pytest.fixture
def make_case(app, make_user):
    """Create a case through the repository, optionally assigned and moved
    to a status, and return its id."""
    admin_holder = {}

    def _make(student, category="Academic", subject="Coursework extension",
              description="I need a short extension because of a family emergency.",
              assign_to=None, status=None):
        with app.app_context():
            case_id, _ = case_repo.create_case(student.id, category, subject, description)
            if assign_to is not None:
                if "admin" not in admin_holder:
                    admin_holder["admin"] = make_user(ROLE_ADMIN)
                admin = user_repo.get_by_id(admin_holder["admin"].id)
                case_repo.assign_case(case_repo.get_case(case_id), assign_to.id, admin)
            if status is not None:
                actor = user_repo.get_by_id(assign_to.id) if assign_to else user_repo.get_by_id(student.id)
                case_repo.change_status(case_repo.get_case(case_id), actor, status, "Status set by test")
        return case_id

    return _make


@pytest.fixture
def people(make_user):
    """A small cast: two students, two caseworkers and one administrator."""
    return SimpleNamespace(
        student=make_user(ROLE_STUDENT, email="asha@student.example.ac.uk", name="Asha Verma"),
        other_student=make_user(ROLE_STUDENT, email="ben@student.example.ac.uk", name="Ben Cole"),
        staff=make_user(ROLE_STAFF, email="kiran@example.ac.uk", name="Kiran Rao"),
        other_staff=make_user(ROLE_STAFF, email="lee@example.ac.uk", name="Lee Park"),
        admin=make_user(ROLE_ADMIN, email="priya@example.ac.uk", name="Priya Nair"),
    )


def audit_actions(app):
    """List of (action, outcome) tuples in the order they were recorded."""
    with app.app_context():
        from app.db import get_audit_db
        rows = get_audit_db().execute("SELECT action, outcome FROM audit_log ORDER BY id").fetchall()
        return [(r["action"], r["outcome"]) for r in rows]


def csrf_token_from(html_bytes):
    match = re.search(rb'name="csrf_token" type="hidden" value="([^"]+)"', html_bytes) or \
        re.search(rb'name="csrf_token" value="([^"]+)"', html_bytes)
    assert match, "page should contain a CSRF token"
    return match.group(1).decode()
