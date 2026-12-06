# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Elevation of privilege. Can someone gain rights they should not have?
(ST-13, ST-14, ST-18, ST-21, ST-25)"""

import pytest
from cryptography.fernet import Fernet

from app.models import users as user_repo
from tests.conftest import PASSWORD, audit_actions, build_app

ADMIN_GET = ["/admin/", "/admin/cases", "/admin/cases/1", "/admin/users", "/admin/users/new",
             "/admin/users/1", "/admin/audit"]
ADMIN_POST = ["/admin/cases/1/assign", "/admin/cases/1/archive", "/admin/users/new", "/admin/users/1/role",
              "/admin/users/1/deactivate", "/admin/users/1/activate", "/admin/users/1/unlock",
              "/admin/users/1/reset-password", "/admin/audit/verify"]


def test_st13_registration_cannot_choose_a_role(app, client):
    """ST-13 (T-20): extra fields such as role=admin are ignored."""
    client.post("/auth/register", data={
        "full_name": "Eve Attacker", "email": "eve@student.example.ac.uk", "student_number": "2100666",
        "course": "BSc Hacking", "password": PASSWORD, "confirm_password": PASSWORD, "accept_privacy": "y",
        "role": "admin", "is_admin": "1", "session_version": "0"})
    with app.app_context():
        user = user_repo.get_by_email("eve@student.example.ac.uk")
    assert user.role == "student" and user.session_version == 1
    c = app.test_client()
    c.post("/auth/login", data={"email": "eve@student.example.ac.uk", "password": PASSWORD})
    assert c.get("/admin/").status_code == 403


@pytest.mark.parametrize("who", ["student", "staff"])
def test_st14_non_admins_are_blocked_from_every_admin_route(app, people, login, make_case, who):
    """ST-14 (T-21): all admin URLs return 403 to students and staff, and are audited."""
    make_case(people.student)
    c = login(getattr(people, who))
    for path in ADMIN_GET:
        assert c.get(path).status_code == 403, path
    for path in ADMIN_POST:
        assert c.post(path, data={"role": "admin", "staff_id": people.staff.id}).status_code == 403, path
    with app.app_context():
        assert user_repo.get_by_id(people.staff.id).role == "staff"
    assert audit_actions(app).count(("access_denied", "denied")) == len(ADMIN_GET) + len(ADMIN_POST)


def test_st14_roles_cannot_cross_into_each_others_areas(people, login, make_case):
    case_id = make_case(people.student, assign_to=people.staff)
    student, staff, admin = login(people.student), login(people.staff), login(people.admin)
    assert student.get("/staff/").status_code == 403
    assert student.get(f"/staff/cases/{case_id}").status_code == 403
    assert staff.get("/student/").status_code == 403
    assert staff.get("/student/cases/new").status_code == 403
    assert admin.get("/student/my-data").status_code == 403       # admins are not students
    assert admin.get("/staff/").status_code == 403                # admins use their own case pages


def test_st18_security_headers_present(client):
    """ST-18 (T-12, T-22): CSP, anti-framing, no-sniff, referrer and permissions policies."""
    headers = client.get("/").headers
    csp = headers["Content-Security-Policy"]
    for directive in ("default-src 'self'", "script-src 'self'", "frame-ancestors 'none'",
                      "object-src 'none'", "form-action 'self'"):
        assert directive in csp
    assert "unsafe-inline" not in csp
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in headers["Permissions-Policy"]


def test_st18_hsts_in_production(tmp_path):
    app = build_app(tmp_path, "production", SECRET_KEY="p" * 40, AUDIT_HMAC_KEY="q" * 40,
                    FIELD_ENCRYPTION_KEYS=Fernet.generate_key().decode())
    headers = app.test_client().get("/", base_url="https://localhost").headers
    assert "max-age=31536000" in headers["Strict-Transport-Security"]


@pytest.mark.parametrize("target, expected", [
    ("https://evil.example/phish", "/dashboard"),
    ("//evil.example", "/dashboard"),
    ("/\\evil.example", "/dashboard"),
    ("javascript:alert(1)", "/dashboard"),
    ("/student/my-data", "/student/my-data"),
])
def test_st21_login_next_parameter_cannot_redirect_off_site(app, people, target, expected):
    """ST-21 (T-23): only local paths are honoured after login."""
    response = app.test_client().post(f"/auth/login?next={target}",
                                      data={"email": people.student.email, "password": PASSWORD})
    assert response.status_code == 302
    assert response.headers["Location"] == expected


def test_st25_admin_cannot_change_or_deactivate_themselves(app, people, login):
    """ST-25 (T-19): an administrator cannot demote or deactivate their own account."""
    admin = login(people.admin)
    assert b"cannot change your own role" in admin.post(
        f"/admin/users/{people.admin.id}/role", data={"role": "staff"}, follow_redirects=True).data
    assert b"cannot deactivate your own" in admin.post(
        f"/admin/users/{people.admin.id}/deactivate", follow_redirects=True).data
    assert b"own account" in admin.get(f"/admin/users/{people.admin.id}").data
    with app.app_context():
        me = user_repo.get_by_id(people.admin.id)
        assert me.role == "admin" and me.is_active


def test_st25_last_active_admin_rule(app, people):
    """ST-25 (T-19): the last active administrator is always recognised as protected.

    Through the web pages this rule matters in a race: admin B's request has
    already passed its role check when admin A demotes B, so B's request
    would otherwise be able to remove A, the only admin left."""
    from app.admin.routes import _is_last_active_admin
    with app.app_context():
        assert _is_last_active_admin(user_repo.get_by_id(people.admin.id)) is True
        assert _is_last_active_admin(user_repo.get_by_id(people.staff.id)) is False
        user_repo.set_role(people.staff.id, "admin")
        assert _is_last_active_admin(user_repo.get_by_id(people.admin.id)) is False
        user_repo.set_active(people.staff.id, False)
        assert _is_last_active_admin(user_repo.get_by_id(people.staff.id)) is False   # inactive
        assert _is_last_active_admin(user_repo.get_by_id(people.admin.id)) is True


def test_st25_one_admin_can_demote_another_and_their_session_ends(app, people, login):
    with app.app_context():
        user_repo.set_role(people.staff.id, "admin")
    other_admin = login(people.staff)
    assert other_admin.get("/admin/").status_code == 200
    result = login(people.admin).post(f"/admin/users/{people.staff.id}/role", data={"role": "staff"},
                                      follow_redirects=True)
    assert b"is now Support Staff" in result.data
    assert other_admin.get("/admin/").status_code == 302      # old admin session is gone
